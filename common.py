"""Shared helpers: topic classification, chat labelling, time handling, CSV output."""
import collections, csv, os, re
from datetime import datetime
from zoneinfo import ZoneInfo

import config

TZ = ZoneInfo(config.TIMEZONE)
SCHOOL = re.compile(config.SCHOOL, re.I)
TOPICS = [(k, label, flags, re.compile(rx, re.I)) for k, label, flags, rx in config.TOPICS]
LABEL = {k: label for k, label, _, _ in config.TOPICS} | {"school": "Coursework (school-driven)", "other": "Unclassified"}
SENSITIVE = {k for k, _, flags, _ in config.TOPICS if "sensitive" in flags}
UTILITY = {k for k, _, flags, _ in config.TOPICS if "utility" in flags} | {"school", "other"}
LEISURE = {k for k, _, flags, _ in config.TOPICS if "leisure" in flags}
RESTAURANT = re.compile(config.RESTAURANT, re.I)
DOING = re.compile(config.DOING, re.I)

# words that show up in AI chats because of the tool, not the topic
CHAT_NOISE = re.compile(r"https?://\S+|\bclaude\b|\bchatgpt\b|\bartifacts?\b|\bprompt\b|\bshow me\b", re.I)


def classify(text):
    """Return the topic key for a piece of text: school first, then places to eat (local errands),
    then the first matching topic, else 'other'."""
    if SCHOOL.search(text):
        return "school"
    if RESTAURANT.search(text):
        return "local"
    for k, _, _, rx in TOPICS:
        if rx.search(text):
            return k
    return "other"


def label_chat(title, summary, messages):
    """Label every message of one conversation.

    Each message gets its own topic. A message keeps a topic different from the chat's
    only if that topic appears at least twice in the chat (filters one-word hits);
    messages that match nothing, or are under 4 words, take the chat's topic.
    The chat's topic comes from its title, then its summary, then its most common message topic.
    """
    def lab(t):
        if len(t.split()) < 4:
            return "other"
        return classify(CHAT_NOISE.sub(" ", t[:600]))
    own = [lab(m) for m in messages]
    counts = collections.Counter(x for x in own if x != "other")
    chat = classify(CHAT_NOISE.sub(" ", title or ""))
    if chat == "other" and summary:
        chat = classify(CHAT_NOISE.sub(" ", summary[:1500]))
    if chat == "other" and counts:
        chat = counts.most_common(1)[0][0]
    return [x if x != "other" and (x == chat or counts[x] >= 2) else chat for x in own]


def local_iso(dt):
    return dt.astimezone(TZ).isoformat(timespec="seconds")


def from_utc_string(s):
    return datetime.fromisoformat(s.replace("Z", "+00:00"))


def write_csv(path, rows, fields):
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)


def read_csv(path):
    return list(csv.DictReader(open(path))) if os.path.exists(path) else []


def drop_automated(conversations, first_text):
    """Drop conversations whose opening message repeats AUTOMATED_REPEATS+ times (scheduled prompts)."""
    firsts = collections.Counter(first_text(c)[:120] for c in conversations if first_text(c))
    auto = {k for k, n in firsts.items() if n >= config.AUTOMATED_REPEATS}
    kept = [c for c in conversations if (first_text(c) or "")[:120] not in auto]
    return kept, len(conversations) - len(kept)
