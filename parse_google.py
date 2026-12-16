"""Parse one or more Google Takeout "My Activity" exports.

Usage:
    python3 -I parse_google.py OUT_DIR NAME=PATH [NAME=PATH ...]

PATH is an unzipped Takeout folder (the folder that contains "My Activity", or its parent).
NAME is a short label for that account, e.g. phone=~/takeout-phone laptop=~/takeout-laptop.

Writes:
    OUT_DIR/google.csv   every kept entry: ts, account, product, source, text, channel, topic
                         (a search and the pages clicked right after it count as one entry)
    OUT_DIR/ai_mode.csv  every Google AI Mode prompt (for follow-up depth)

Only English-language Takeout exports are supported (it matches titles like "Searched for ...").
"""
import collections, json, os, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # -I skips the script's own folder; add it back (code only, not data)

import config
from common import classify, from_utc_string, local_iso, write_csv

PRODUCTS = ["Search", "AI Mode", "Image Search", "Images", "YouTube", "Shopping", "Video Search", "Google TV", "Maps"]


def find_activity_dir(path):
    for cand in (path, os.path.join(path, "Takeout")):
        if os.path.isdir(os.path.join(cand, "My Activity")):
            return os.path.join(cand, "My Activity")
    sys.exit(f"No 'My Activity' folder found under {path}")


def kind_of(product, title):
    """Map a Takeout title to (source, text), or (None, None) for entries that aren't content."""
    if title.startswith("Searched for "):
        src = {"YouTube": "yt_search", "AI Mode": "ai_mode"}.get(product, "search")
        return src, title[len("Searched for "):]
    if product == "YouTube":
        for prefix, src in (("Watched ", "yt_watch"), ("Liked ", "yt_like"), ("Disliked ", "yt_dislike"), ("Voted on ", "yt_vote")):
            if title.startswith(prefix):
                return src, title[len(prefix):]
        return None, None
    if product == "Google TV":
        return ("tv_watch", title[8:]) if title.startswith("Watched ") else (None, None)
    if product == "Maps":
        return ("maps_dir", title[len("Directions to "):]) if title.startswith("Directions to ") else (None, None)
    for prefix, src in (("Visited ", "visit"), ("Viewed ", "viewed"), ("Watched ", "visit")):
        if title.startswith(prefix):
            return src, title[len(prefix):]
    return None, None


def merge_clicks(rows):
    """A search and the pages visited within CLICK_MERGE_SECONDS after it (same account) are one intent:
    keep the search, drop the clicks. If the search matched no topic but a clicked page did, the search
    takes that page's topic."""
    if not config.CLICK_MERGE_SECONDS:
        return rows, 0, 0
    drop, upgraded, last = set(), 0, {}
    order = sorted(range(len(rows)), key=lambda i: (rows[i]["account"], rows[i]["ts"]))
    for i in order:
        r = rows[i]
        t = from_utc_string(r["ts"])
        if r["source"] in ("search", "ai_mode"):
            last[r["account"]] = (i, t)
        elif r["source"] in ("visit", "viewed") and r["account"] in last:
            j, ts = last[r["account"]]
            if 0 <= (t - ts).total_seconds() <= config.CLICK_MERGE_SECONDS:
                drop.add(i)
                if rows[j]["topic"] == "other" and r["topic"] not in ("other", "maps"):
                    rows[j]["topic"] = r["topic"]
                    upgraded += 1
    return [r for i, r in enumerate(rows) if i not in drop], len(drop), upgraded


def main():
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    out_dir, accounts = sys.argv[1], [a.split("=", 1) for a in sys.argv[2:]]
    rows, ai, removed = [], [], collections.Counter()
    for name, path in accounts:
        act = find_activity_dir(os.path.expanduser(path))
        for product in PRODUCTS:
            f = os.path.join(act, product, "MyActivity.json")
            if not os.path.exists(f):
                continue
            for x in json.load(open(f)):
                if any(d.get("name") == "From Google Ads" for d in x.get("details", [])):
                    removed["ads"] += 1
                    continue
                src, text = kind_of(product, x.get("title", ""))
                text = (text or "").strip()
                if src is None:
                    removed["not content (notifications, app launches, ...)"] += 1
                    continue
                if not text or text.startswith("http") or text.lower().startswith("a video that has been removed"):
                    removed["no usable text"] += 1
                    continue
                ts = local_iso(from_utc_string(x["time"]))
                channel = (x.get("subtitles") or [{}])[0].get("name", "")
                row = dict(ts=ts, account=name, product=product, source=src, text=text, channel=channel)
                rows.append(row)
                if src == "ai_mode":
                    ai.append(dict(ts=ts, account=name, text=text))
    # exact duplicates, then the same text re-logged within 2 minutes (Google often logs a query twice,
    # and logs AI Mode prompts under Search too)
    rows.sort(key=lambda r: r["ts"])
    seen, last, kept = set(), {}, []
    for r in rows:
        k = (r["account"], r["source"], r["ts"], r["text"])
        if k in seen:
            removed["exact duplicates"] += 1
            continue
        seen.add(k)
        fam = "query" if r["source"] in ("search", "ai_mode") else r["source"]
        nk = (r["account"], fam, r["text"].lower())
        t = from_utc_string(r["ts"])
        if nk in last and (t - last[nk]).total_seconds() <= 120:
            removed["near duplicates (same text within 2 min)"] += 1
            last[nk] = t
            continue
        last[nk] = t
        r["topic"] = "maps" if r["source"] == "maps_dir" else classify(f"{r['text']} {r['channel'] if r['source'].startswith('yt') else ''}")
        kept.append(r)
    kept, merged, upgraded = merge_clicks(kept)
    removed["clicks merged into the search before them"] += merged
    if upgraded:
        print(f"  {upgraded} unlabelled searches took the topic of the page clicked right after")
    ai_seen, ai_kept = set(), []
    for a in sorted(ai, key=lambda a: a["ts"]):
        k = (a["account"], a["ts"], a["text"].lower())
        if k not in ai_seen:
            ai_seen.add(k)
            a["topic"] = classify(a["text"])
            ai_kept.append(a)
    write_csv(os.path.join(out_dir, "google.csv"), kept, ["ts", "account", "product", "source", "text", "channel", "topic"])
    write_csv(os.path.join(out_dir, "ai_mode.csv"), ai_kept, ["ts", "account", "text", "topic"])
    print(f"kept {len(kept)} entries, {len(ai_kept)} AI Mode prompts")
    for k, v in removed.most_common():
        print(f"  removed {v:6d}  {k}")
    by = collections.Counter((r["account"], r["source"]) for r in kept)
    for (acct, src), n in sorted(by.items()):
        print(f"  {acct:10s} {src:10s} {n:6d}")


if __name__ == "__main__":
    main()
