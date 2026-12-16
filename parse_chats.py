"""Parse ChatGPT and/or Claude data exports into one table of the messages you sent.

Usage:
    python3 -I parse_chats.py OUT_DIR [--chatgpt EXPORT_DIR] [--claude CONVERSATIONS_JSON]

--chatgpt  the unzipped ChatGPT export folder (contains conversations*.json)
--claude   the conversations.json file from an unzipped Claude export

Writes OUT_DIR/chats.csv: ts, tool, conv, title, words, topic, text (first 300 characters).

Only your own messages are kept, and only the version you ended up with: edited or
regenerated branches are skipped. Conversations whose opening message repeats
(scheduled or automated prompts) are dropped.
"""
import sys, argparse, collections, glob, json, os, statistics

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # -I skips the script's own folder; add it back (code only, not data)
from datetime import datetime, timezone

from common import drop_automated, from_utc_string, label_chat, local_iso, write_csv


def chatgpt_conversations(folder):
    files = sorted(glob.glob(os.path.join(folder, "conversations*.json")))
    if not files:
        raise SystemExit(f"No conversations*.json in {folder}")
    convs = []
    for f in files:
        convs += json.load(open(f))
    out = []
    for c in convs:
        msgs, node = [], c.get("current_node")
        while node:  # walk the branch you ended on, from the last message back to the first
            n = c["mapping"].get(node)
            if not n:
                break
            m = n.get("message")
            if m and m["author"]["role"] == "user" and m.get("create_time") \
                    and not (m.get("metadata") or {}).get("is_visually_hidden_from_conversation"):
                text = " ".join(p for p in (m["content"].get("parts") or []) if isinstance(p, str)).strip()
                if text:
                    msgs.append((datetime.fromtimestamp(m["create_time"], timezone.utc), text))
            node = n.get("parent")
        if msgs:
            out.append(dict(id=c.get("id") or c.get("conversation_id"), title=c.get("title") or "", summary="", msgs=sorted(msgs)))
    return out


def claude_conversations(path):
    out = []
    for c in json.load(open(path)):
        ms = c.get("chat_messages") or []
        if not ms:
            continue
        by_id = {m["uuid"]: m for m in ms}
        node, seen, msgs = max(ms, key=lambda m: m["created_at"]), set(), []
        while node and node["uuid"] not in seen:  # walk back from the newest message
            seen.add(node["uuid"])
            if node.get("sender") == "human":
                text = (node.get("text") or " ".join(p.get("text", "") for p in node.get("content") or [] if p.get("type") == "text")).strip()
                if text and not text.lower().startswith("[artifact comment"):
                    msgs.append((from_utc_string(node["created_at"]), text))
            node = by_id.get(node.get("parent_message_uuid"))
        if msgs:
            out.append(dict(id=c["uuid"], title=c.get("name") or "", summary=c.get("summary") or "", msgs=sorted(msgs)))
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("out_dir")
    ap.add_argument("--chatgpt")
    ap.add_argument("--claude")
    a = ap.parse_args()
    if not (a.chatgpt or a.claude):
        ap.error("give --chatgpt and/or --claude")
    rows = []
    for tool, convs in (("chatgpt", chatgpt_conversations(os.path.expanduser(a.chatgpt)) if a.chatgpt else []),
                        ("claude", claude_conversations(os.path.expanduser(a.claude)) if a.claude else [])):
        if not convs:
            continue
        convs, dropped = drop_automated(convs, lambda c: c["msgs"][0][1] if c["msgs"] else "")
        for c in convs:
            topics = label_chat(c["title"], c["summary"], [t for _, t in c["msgs"]])
            for (ts, text), topic in zip(c["msgs"], topics):
                rows.append(dict(ts=local_iso(ts), tool=tool, conv=c["id"], title=c["title"][:80], words=len(text.split()),
                                 topic=topic, text=text[:300].replace("\n", " ")))
        lens = [len(c["msgs"]) for c in convs]
        print(f"{tool}: {len(convs)} conversations, {sum(lens)} of your messages "
              f"(median {statistics.median(lens)} per chat, longest {max(lens)}); {dropped} automated chats dropped")
    rows.sort(key=lambda r: r["ts"])
    write_csv(os.path.join(a.out_dir, "chats.csv"), rows, ["ts", "tool", "conv", "title", "words", "topic", "text"])
    print("topics:", ", ".join(f"{k} {n}" for k, n in collections.Counter(r["topic"] for r in rows).most_common(12)))


if __name__ == "__main__":
    main()
