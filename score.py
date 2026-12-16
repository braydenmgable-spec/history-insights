"""Score how durable each interest is, across Google and AI chats.

Usage:
    python3 -I score.py OUT_DIR [--all] [--show-sensitive] [--keep-oneoffs]

Reads OUT_DIR/google.csv, OUT_DIR/ai_mode.csv and OUT_DIR/chats.csv (any that exist).
Writes OUT_DIR/scores.csv (every topic) and prints the ranking.

By default the printout shows direction-relevant topics only. --all adds leisure topics (flagged in
config.py) and past bursts (topics that have faded). Sensitive topics stay hidden unless --show-sensitive.

Cleaning applied before scoring (settings in config.py):
  - chat filler (replies of FILLER_MAX_WORDS words or fewer) adds follow-up depth but isn't an entry
  - one-off lookups are dropped: a topic's entries count only inside an episode (EPISODE_MIN_ENTRIES+
    entries, or 2+ days, with gaps of EPISODE_GAP_DAYS or less). --keep-oneoffs turns this off.

Durability = 100 x (presence x 0.30 + recurrence x 0.20 + self-started x 0.15 + volume x 0.10 + depth x 0.25)
  presence      share of observed months where the topic shows up (2+ entries)
  recurrence    came back after 2+ quiet months (twice = full marks), or steady since its first active month
  self-started  how much of it you typed or clicked yourself, vs. passively watched
  volume        log of entry count, scaled to the biggest topic (counts least on purpose)
  depth         log of follow-up questions (AI Mode threads + chat follow-ups weighted by length)
Weights live in config.py.
"""
import sys, argparse, collections, math, os

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # -I skips the script's own folder; add it back (code only, not data)
from datetime import date, datetime

import config
from common import LABEL, LEISURE, SENSITIVE, UTILITY, DOING, read_csv, write_csv

SELF = {"search": 1, "ai_mode": 1, "yt_search": 1, "visit": 1, "viewed": 1, "maps_dir": 1, "yt_like": 0.5, "yt_dislike": 0.5,
        "chat": 1}  # anything else (watch history, polls) counts as passive
TYPED = {"search", "ai_mode", "yt_search"}


def month_index(m):
    return int(m[:4]) * 12 + int(m[5:7]) - 1


def episodes_only(rows):
    """Keep a topic's entries only where they cluster: same-topic entries no more than EPISODE_GAP_DAYS apart
    form an episode, which counts if it has EPISODE_MIN_ENTRIES+ entries or spans 2+ days."""
    by, kept, dropped = collections.defaultdict(list), [], 0
    for r in rows:
        by[r["topic"]].append(r)
    for R in by.values():
        R.sort(key=lambda r: r["day"])
        ep = [R[0]]
        def flush(ep):
            nonlocal dropped
            if len(ep) >= config.EPISODE_MIN_ENTRIES or len({r["day"] for r in ep}) >= 2:
                kept.extend(ep)
            else:
                dropped += len(ep)
        for r in R[1:]:
            if (date.fromisoformat(r["day"]) - date.fromisoformat(ep[-1]["day"])).days <= config.EPISODE_GAP_DAYS:
                ep.append(r)
            else:
                flush(ep)
                ep = [r]
        flush(ep)
    return kept, dropped


def ai_mode_followups(rows):
    """Group AI Mode prompts into threads (same account, < AI_MODE_THREAD_GAP apart); follow-ups = prompts after the first."""
    rows = sorted(rows, key=lambda r: (r["account"], r["ts"]))
    threads = []
    for r in rows:
        t = datetime.fromisoformat(r["ts"])
        if threads and threads[-1][-1][0] == r["account"] and (t - threads[-1][-1][1]).total_seconds() <= config.AI_MODE_THREAD_GAP:
            threads[-1].append((r["account"], t, r["topic"]))
        else:
            threads.append([(r["account"], t, r["topic"])])
    fu = collections.Counter()
    for th in threads:
        c = collections.Counter(tp for _, _, tp in th if tp != "other")
        if c and len(th) > 1:
            fu[c.most_common(1)[0][0]] += len(th) - 1
    return fu


def chat_followups(chats, kept_ids):
    """Follow-up messages weighted by length, capped per message and per conversation. Positions count every
    message; a follow-up adds depth if it survived the one-off filter, or if it is filler."""
    fu, pos, used = collections.Counter(), collections.Counter(), collections.Counter()
    for r in sorted(chats, key=lambda r: r["ts"]):
        k = r["conv"]
        pos[k] += 1
        if pos[k] < 2 or used[k] >= config.MAX_UNITS_PER_CHAT:
            continue
        if r["id"] not in kept_ids and not r["filler"]:
            continue
        w = min(min(r["words"], config.WORDS_PER_UNIT * config.MAX_UNITS_PER_MESSAGE) / config.WORDS_PER_UNIT,
                config.MAX_UNITS_PER_CHAT - used[k])
        used[k] += w
        fu[r["topic"]] += w
    return fu


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("out_dir")
    ap.add_argument("--all", action="store_true", help="also show leisure topics and past bursts")
    ap.add_argument("--show-sensitive", action="store_true")
    ap.add_argument("--keep-oneoffs", action="store_true", help="don't drop lone one-off lookups")
    a = ap.parse_args()
    google = read_csv(os.path.join(a.out_dir, "google.csv"))
    chats_raw = read_csv(os.path.join(a.out_dir, "chats.csv"))
    ai = read_csv(os.path.join(a.out_dir, "ai_mode.csv"))
    if not (google or chats_raw):
        raise SystemExit("Nothing to score: run parse_google.py and/or parse_chats.py first.")

    rows = []
    for r in google:
        if r["ts"][:7] >= config.WINDOW_START:
            rows.append(dict(ts=r["ts"], m=r["ts"][:7], day=r["ts"][:10], src=r["source"], topic=r["topic"], text=r["text"],
                             conv=None, words=len(r["text"].split()), filler=False))
    chats = []
    for r in chats_raw:
        if r["ts"][:7] >= config.WINDOW_START:
            w = int(r["words"])
            chats.append(dict(ts=r["ts"], m=r["ts"][:7], day=r["ts"][:10], src="chat", topic=r["topic"], text=r["text"],
                              conv=r["conv"], words=w, filler=w <= config.FILLER_MAX_WORDS))
    everything = rows + chats
    for i, r in enumerate(everything):
        r["id"] = i

    # observed months come from all activity, before any filtering, so every topic shares one baseline
    month_n = collections.Counter(r["m"] for r in everything if SELF.get(r["src"], 0) == 1)
    obs = sorted(m for m, n in month_n.items() if n >= config.MIN_MONTH_ENTRIES)
    if not obs:
        raise SystemExit(f"No month has {config.MIN_MONTH_ENTRIES}+ entries; lower MIN_MONTH_ENTRIES in config.py.")
    oi = {m: i for i, m in enumerate(obs)}

    entries = [r for r in everything if not r["filler"]]
    dropped = 0
    if not a.keep_oneoffs:
        entries, dropped = episodes_only(entries)
    kept_ids = {r["id"] for r in entries}

    depth = ai_mode_followups([r for r in ai if r["ts"][:7] >= config.WINDOW_START]) + chat_followups(chats, kept_ids)
    by = collections.defaultdict(list)
    for r in entries:
        by[r["topic"]].append(r)
    keys = [k for k, v in by.items() if k not in UTILITY and k != "maps" and len(v) >= config.MIN_TOPIC_ENTRIES]
    if not keys:
        raise SystemExit("No topic has enough entries to score.")
    nmax = max(len(by[k]) for k in keys)
    dmax = max([depth.get(k, 0) for k in keys] + [1])
    latest = max(month_index(r["m"]) for r in everything)
    W = config.WEIGHTS
    out = []
    for k in keys:
        R = by[k]
        mc = collections.Counter(r["m"] for r in R)
        active = [m for m in obs if mc.get(m, 0) >= 2]
        first = active[0] if active else min(mc)
        since = len([m for m in obs if m >= first]) or 1
        idx = [oi[m] for m in active]
        returns = sum(1 for x, y in zip(idx, idx[1:]) if y - x - 1 >= 2)
        presence = len(active) / len(obs)
        recurrence = max(min(returns, 2) / 2, len(active) / since)
        self_started = sum(SELF.get(r["src"], 0) for r in R) / len(R)
        volume = math.log1p(len(R)) / math.log1p(nmax)
        dep = math.log1p(depth.get(k, 0)) / math.log1p(dmax)
        score = 100 * (W["presence"] * presence + W["recurrence"] * recurrence + W["self_started"] * self_started
                       + W["volume"] * volume + W["depth"] * dep)
        typed = [r for r in R if r["src"] in TYPED]
        doing = sum(1 for r in typed if DOING.search(r["text"])) / len(typed) if typed else 0.0
        peak = max(mc, key=mc.get)
        recent = sum(n for m, n in mc.items() if month_index(m) > latest - config.PAST_RECENT_MONTHS) / len(R)
        past = recent < config.PAST_RECENT_SHARE and month_index(peak) <= latest - config.PAST_PEAK_MONTHS
        kind = "leisure" if k in LEISURE else ("past burst" if past else "direction")
        out.append(dict(topic=k, label=LABEL.get(k, k), kind=kind, score=round(score, 1), entries=len(R),
                        chat_messages=sum(1 for r in R if r["src"] == "chat"), months_active=len(active), observed_months=len(obs),
                        followup_units=round(depth.get(k, 0), 1), doing_share=round(doing, 2),
                        mode="doing" if doing >= 0.3 else ("mixed" if doing >= 0.2 else "consuming"),
                        recent_share=round(recent, 2), first=first, peak=peak, last=max(mc), sensitive=k in SENSITIVE))
    out.sort(key=lambda r: -r["score"])
    write_csv(os.path.join(a.out_dir, "scores.csv"), out, list(out[0]))

    print(f"{len(obs)} observed months ({obs[0]} to {obs[-1]}); {sum(r['filler'] for r in chats)} filler chat replies "
          f"and {dropped} one-off entries left out of the counts\n")
    print(f"{'#':>2} {'topic':30s} {'kind':10s} {'score':>5} {'entries':>7} {'months':>6} {'depth':>6} {'mode':9s} first    peak     last")
    hidden = collections.Counter()
    shown = 0
    for r in out:
        if r["sensitive"] and not a.show_sensitive:
            hidden["sensitive"] += 1
            continue
        if r["kind"] != "direction" and not a.all:
            hidden[r["kind"]] += 1
            continue
        shown += 1
        print(f"{shown:2d} {r['label'][:30]:30s} {r['kind']:10s} {r['score']:5.1f} {r['entries']:7d} {r['months_active']:6d} "
              f"{r['followup_units']:6.1f} {r['mode']:9s} {r['first']}  {r['peak']}  {r['last']}")
    if hidden:
        notes = []
        if hidden["leisure"] or hidden["past burst"]:
            notes.append(f"{hidden['leisure']} leisure and {hidden['past burst']} past-burst topics hidden (add --all)")
        if hidden["sensitive"]:
            notes.append(f"{hidden['sensitive']} sensitive topics hidden (add --show-sensitive)")
        print("\n(" + "; ".join(notes) + ". Everything is in scores.csv.)")
    print("Topics with fewer than about 70 entries can swing several points with small changes; read their scores loosely.")


if __name__ == "__main__":
    main()
