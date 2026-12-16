"""Check how well the topic rules fit YOUR history, so you can tune config_local.py.

Usage:
    python3 -I audit.py OUT_DIR [--topic KEY] [--examples N]

Reads OUT_DIR/google.csv and OUT_DIR/chats.csv. Prints, for your typed Google searches:
  1. coverage: how much is labelled, and the most repeated searches that matched no topic
  2. the most common words among unlabelled searches (hints for topics you're missing)
  3. for each topic, which keyword pulled in the most searches, with examples
     (a common word matching the wrong things shows up here first, e.g. "eat" inside "great")
  4. a random sample of labelled searches to check by hand

Everything stays on your machine; this only reads files you already produced.
"""
import sys, argparse, collections, os, random, re

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # -I skips the script's own folder; add it back (code only, not data)

from common import LABEL, SENSITIVE, TOPICS, read_csv

STOP = set("the a an of to in for and is on with how what my i do can does you it are be at from near me best vs or by your "
           "this that when why who where which was have has get like there out much many should".split())


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("out_dir")
    ap.add_argument("--topic", help="only audit this topic key")
    ap.add_argument("--examples", type=int, default=3)
    ap.add_argument("--show-sensitive", action="store_true")
    a = ap.parse_args()
    google = [r for r in read_csv(os.path.join(a.out_dir, "google.csv")) if r["source"] in ("search", "ai_mode")]
    chats = read_csv(os.path.join(a.out_dir, "chats.csv"))
    if not google:
        raise SystemExit("No typed searches found: run parse_google.py first.")
    hide = set() if a.show_sensitive else SENSITIVE

    if not a.topic:
        other = [r for r in google if r["topic"] == "other"]
        print(f"== 1. Coverage: {len(google) - len(other)} of {len(google)} typed searches labelled "
              f"({100 * (len(google) - len(other)) / len(google):.0f}%); chats: "
              f"{sum(1 for r in chats if r['topic'] != 'other')} of {len(chats)} messages labelled")
        print("   Most repeated unlabelled searches (add a topic or keyword for the ones that matter):")
        for q, n in collections.Counter(r["text"].lower().strip() for r in other).most_common(20):
            print(f"   {n:4d}  {q[:80]}")
        print("\n== 2. Common words in unlabelled searches")
        words = collections.Counter(w for r in other for w in re.findall(r"[a-z][a-z0-9']+", r["text"].lower())
                                    if w not in STOP and len(w) > 2)
        print("   " + ", ".join(f"{w} {n}" for w, n in words.most_common(40)))

    print("\n== 3. Which keyword pulled each topic's searches in")
    for k, _, _, rx in TOPICS:
        if (a.topic and k != a.topic) or (k in hide and not a.topic):
            continue
        rs = [r for r in google if r["topic"] == k]
        if not rs:
            continue
        hits, ex = collections.Counter(), collections.defaultdict(list)
        for r in rs:
            m = rx.search(r["text"])
            key = m.group(0).lower() if m else "(via a clicked page or chat context)"
            hits[key] += 1
            ex[key].append(r["text"][:70])
        print(f"\n   {LABEL[k]} [{k}]: {len(rs)} searches")
        for key, n in hits.most_common(6):
            uniq = sorted(set(ex[key]))
            sample = random.Random(key).sample(uniq, min(a.examples, len(uniq)))
            print(f"   {n:5d}  {key!r:24s} e.g. " + " | ".join(sample))

    print("\n== 4. Random labelled searches to check by hand (aim for 8+ of 10 right)")
    pool = [r for r in google if r["topic"] not in ("other",) and r["topic"] not in hide and (not a.topic or r["topic"] == a.topic)]
    for r in random.Random(7).sample(pool, min(15, len(pool))):
        print(f"   {r['topic']:14s} {r['text'][:80]}")


if __name__ == "__main__":
    main()
