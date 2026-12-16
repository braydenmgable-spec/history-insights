"""Look for less obvious patterns in your history.

Usage:
    python3 -I patterns.py OUT_DIR [--show-sensitive]

Reads OUT_DIR/google.csv and OUT_DIR/chats.csv. Prints:
  - gaps: stretches with no typed searches
  - questions you typed on many different days
  - how your query style changed (how-to, best, should-I, vs, near me)
  - which topics you look up late at night, and which on weekends
  - which tool each topic lives in (Google, AI Mode, ChatGPT, Claude)
  - the month each topic first showed up
  - your busiest days, and how long your chat messages are over time
"""
import sys, argparse, collections, os, re, statistics

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # -I skips the script's own folder; add it back (code only, not data)
from datetime import datetime

from common import SENSITIVE, UTILITY, read_csv

STYLE = {"how to": r"\bhow (to|do|can)\b", "best": r"\bbest\b|\btop \d", "should I": r"\bshould i\b|\bworth it\b",
         "vs": r"\bvs\.?\b|\bversus\b", "why": r"^why\b|\bwhy (do|does|is|are)\b", "near me": r"near me"}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("out_dir")
    ap.add_argument("--show-sensitive", action="store_true")
    a = ap.parse_args()
    hide = set() if a.show_sensitive else SENSITIVE
    google = read_csv(os.path.join(a.out_dir, "google.csv"))
    chats = read_csv(os.path.join(a.out_dir, "chats.csv"))
    typed = [r for r in google if r["source"] in ("search", "ai_mode")]
    for r in google + chats:
        r["dt"] = datetime.fromisoformat(r["ts"])
    everything = [r for r in typed + chats if r["topic"] not in hide]

    if typed:
        print("== Gaps: 21+ days with no typed searches")
        days = sorted({r["dt"].date() for r in typed})
        gaps = sorted(((b - a_).days, a_, b) for a_, b in zip(days, days[1:]) if (b - a_).days >= 21)
        for n, s, e in reversed(gaps[-5:]):
            print(f"  {n:4d} days  {s} -> {e}")

        print("\n== Same search on many different days")
        seen = collections.defaultdict(set)
        for r in typed:
            if r["topic"] not in hide:
                seen[re.sub(r"\s+", " ", r["text"].lower().strip())].add(r["ts"][:10])
        for q, ds in sorted(seen.items(), key=lambda kv: -len(kv[1]))[:15]:
            if len(ds) >= 3:
                print(f"  {len(ds):3d} days  {min(ds)} .. {max(ds)}  {q[:70]}")

        print("\n== Query style by half-year (share of typed searches)")
        half = collections.defaultdict(list)
        for r in typed:
            half[r["ts"][:4] + ("-H1" if int(r["ts"][5:7]) <= 6 else "-H2")].append(r["text"].lower())
        for h in sorted(half):
            t = half[h]
            if len(t) >= 50:
                print(f"  {h} n={len(t):5d}  " + "  ".join(f"{k} {100 * sum(bool(re.search(p, x)) for x in t) / len(t):4.1f}%" for k, p in STYLE.items()))
    if chats:
        yrs = sorted({r["ts"][:4] for r in chats})
        print("  'should I' share of your chat messages by year: " + ", ".join(
            f"{y} {100 * sum(bool(re.search(STYLE['should I'], r['text'].lower())) for r in chats if r['ts'][:4] == y) / max(1, sum(1 for r in chats if r['ts'][:4] == y)):.1f}%" for y in yrs))

    by = collections.defaultdict(list)
    for r in everything:
        if r["topic"] not in UTILITY:
            by[r["topic"]].append(r)
    big = [k for k, v in sorted(by.items(), key=lambda kv: -len(kv[1])) if len(v) >= 40]

    print("\n== Time of day and week by topic")
    print(f"  {'topic':16s} {'n':>5}  {'10pm-4am':>8}  {'Fri+Sat':>7}  {'Mon':>5}  median hour")
    for k in big:
        R = by[k]
        late = sum(1 for r in R if r["dt"].hour >= 22 or r["dt"].hour < 4) / len(R)
        wd = collections.Counter(r["dt"].weekday() for r in R)
        print(f"  {k:16s} {len(R):5d}  {100 * late:7.1f}%  {100 * (wd[4] + wd[5]) / len(R):6.1f}%  {100 * wd[0] / len(R):4.1f}%  {statistics.median(r['dt'].hour for r in R):5.1f}")

    print("\n== Which tool each topic lives in")
    for k in big:
        c = collections.Counter("Google AI Mode" if r.get("source") == "ai_mode" else ("Google" if "source" in r else r["tool"]) for r in by[k])
        n = sum(c.values())
        print(f"  {k:16s} n={n:5d}  " + "  ".join(f"{t} {100 * c[t] / n:3.0f}%" for t in ("Google", "Google AI Mode", "chatgpt", "claude") if c[t]))

    print("\n== Month each topic first reached 5 entries")
    first = collections.defaultdict(list)
    for k, R in by.items():
        mc = collections.Counter(r["ts"][:7] for r in R)
        m = next((m for m in sorted(mc) if mc[m] >= 5), None)
        if m:
            first[m].append(k)
    for m in sorted(first):
        print(f"  {m}: {', '.join(sorted(first[m]))}")

    print("\n== Busiest days")
    day = collections.defaultdict(list)
    for r in everything:
        day[r["ts"][:10]].append(r["topic"])
    for d, tops in sorted(day.items(), key=lambda kv: -len(kv[1]))[:8]:
        print(f"  {d} {datetime.fromisoformat(d).strftime('%a')} n={len(tops):4d}  " + ", ".join(f"{k} {n}" for k, n in collections.Counter(tops).most_common(3)))

    if chats:
        print("\n== Median words per chat message, by quarter")
        q = collections.defaultdict(list)
        for r in chats:
            q[f"{r['ts'][:4]}-Q{(int(r['ts'][5:7]) - 1) // 3 + 1}"].append(int(r["words"]))
        print("  " + "  ".join(f"{k} {statistics.median(v):.0f}" for k, v in sorted(q.items())))
    if hide:
        print("\n(sensitive topics left out; add --show-sensitive to include them)")


if __name__ == "__main__":
    main()
