"""Generate a small fake history (Google Takeout, ChatGPT and Claude exports) for trying the tools.

Usage:
    python3 -I make_sample.py SAMPLE_DIR

Everything is invented: a made-up person who gets into running, then cooking, goes through a job-hunting
phase that ends, then starts a side business. The sample also includes clicks right after searches, one-off
lookups, short "yes please" chat replies and an automated daily prompt, so every cleaning rule has something to do.
"""
import json, os, random, sys, uuid
from datetime import datetime, timedelta, timezone

random.seed(7)
START = datetime(2024, 1, 1, tzinfo=timezone.utc)

PHASES = [  # (first day, last day, weight, queries)
    (0, 900, 3, ["weather tomorrow", "pizza near me", "coffee near me", "gym hours", "how to reset password"]),
    (0, 900, 2, ["best running shoes", "5k training plan for beginners", "how to run faster", "marathon pace calculator", "zone 2 cardio"]),
    (120, 900, 2, ["high protein breakfast ideas", "meal prep recipes", "how many calories in rice", "easy chicken recipes", "protein per day"]),
    (300, 500, 2, ["best laptop for students", "laptop vs tablet for college", "how to apply for internship", "resume template", "career fair tips"]),
    (420, 640, 3, ["how to start an llc", "shopify vs etsy", "business idea for students", "how to price a product", "marketing on a budget"]),
    (600, 900, 1, ["stoic philosophy books", "meaning of life philosophy", "existential questions", "best ethics books"]),
    (0, 900, 1, ["new movie trailers", "best netflix series", "concert tickets", "playlist for studying"]),
]
ONE_OFFS = ["how tall is the eiffel tower", "how old is the oldest tree", "what is a quokka", "who invented the stapler",
            "how far is the moon", "why is the sky blue", "how many bones in a shark"]
CHATS = [
    ("Couch to 5k plan", 40, ["I want to run my first 5k in eight weeks, can you make me a training plan?", "yes please",
                               "What should my easy pace be if my current mile is about ten minutes?",
                               "My shins hurt after the last run, should I take a rest day or keep going slowly?"]),
    ("Meal prep for the week", 150, ["Help me plan a week of high protein meal prep recipes on a student budget",
                                     "Can you swap the salmon for chicken and recalculate the calories and protein?"]),
    ("Side business pricing", 450, ["I am starting a small business selling custom phone cases, how should I think about pricing?",
                                    "What does it cost to set up an llc and a shopify store, step by step?", "done",
                                    "Write me a simple marketing plan for the first month with almost no money."]),
]


def ts(day, rng):
    return (START + timedelta(days=day, hours=rng.randint(8, 23), minutes=rng.randint(0, 59))).strftime("%Y-%m-%dT%H:%M:%S.000Z")


def main():
    out = sys.argv[1] if len(sys.argv) > 1 else "sample"
    act = os.path.join(out, "takeout", "Takeout", "My Activity")
    search, ai = [], []
    for day in range(0, 900):
        if 330 <= day < 380:  # a gap with no searches, like a phone switch
            continue
        for first, last, weight, qs in PHASES:
            if first <= day <= last and random.random() < 0.35 * weight:
                q = random.choice(qs)
                t0 = ts(day, random)
                search.append({"header": "Search", "title": f"Searched for {q}", "time": t0, "products": ["Search"]})
                if random.random() < 0.4:  # clicked a result right after searching
                    t1 = (datetime.fromisoformat(t0.replace("Z", "+00:00")) + timedelta(seconds=random.randint(5, 60))).strftime("%Y-%m-%dT%H:%M:%S.000Z")
                    search.append({"header": "Search", "title": f"Visited {q.title()} - A Guide | example.com", "time": t1, "products": ["Search"]})
                if random.random() < 0.1:
                    t = ts(day, random)
                    ai.append({"header": "AI Mode", "title": f"Searched for {q}", "time": t})
                    if random.random() < 0.5:
                        t2 = (datetime.fromisoformat(t.replace("Z", "+00:00")) + timedelta(minutes=2)).strftime("%Y-%m-%dT%H:%M:%S.000Z")
                        ai.append({"header": "AI Mode", "title": f"Searched for {random.choice(qs)} for beginners", "time": t2})
    for q in ONE_OFFS:
        search.append({"header": "Search", "title": f"Searched for {q}", "time": ts(random.randint(0, 899), random), "products": ["Search"]})
    search.append({"header": "Search", "title": "Searched for running shoes sale", "time": ts(5, random), "details": [{"name": "From Google Ads"}]})
    for name, items in (("Search", search), ("AI Mode", ai)):
        os.makedirs(os.path.join(act, name), exist_ok=True)
        json.dump(items, open(os.path.join(act, name, "MyActivity.json"), "w"))

    gpt, claude = [], []
    for i, (title, day, msgs) in enumerate(CHATS):
        if i < 2:  # ChatGPT export format: a tree of nodes, walked from current_node
            mapping, parent = {}, None
            for j, m in enumerate(msgs):
                nid = str(uuid.UUID(int=random.getrandbits(128)))
                t = (START + timedelta(days=day + j, hours=20)).timestamp()
                mapping[nid] = {"parent": parent, "message": {"author": {"role": "user"}, "create_time": t, "content": {"parts": [m]}, "metadata": {}}}
                parent = nid
            gpt.append({"id": f"conv-{i}", "title": title, "current_node": parent, "mapping": mapping})
        else:  # Claude export format: a flat list with parent ids
            cm, parent = [], "00000000-0000-4000-8000-000000000000"
            for j, m in enumerate(msgs):
                mid = str(uuid.UUID(int=random.getrandbits(128)))
                cm.append({"uuid": mid, "sender": "human", "text": m, "content": [{"type": "text", "text": m}],
                           "created_at": ts(day + j, random), "parent_message_uuid": parent})
                parent = mid
            claude.append({"uuid": f"chat-{i}", "name": title, "summary": "", "chat_messages": cm})
    for k in range(6):  # an automated daily prompt, which the parser should drop
        mid = str(uuid.UUID(int=random.getrandbits(128)))
        claude.append({"uuid": f"auto-{k}", "name": "Daily digest", "summary": "", "chat_messages": [
            {"uuid": mid, "sender": "human", "text": "Write my daily news digest for today.", "content": [], "created_at": ts(700 + k, random),
             "parent_message_uuid": "00000000-0000-4000-8000-000000000000"}]})
    os.makedirs(os.path.join(out, "chatgpt"), exist_ok=True)
    os.makedirs(os.path.join(out, "claude"), exist_ok=True)
    json.dump(gpt, open(os.path.join(out, "chatgpt", "conversations-000.json"), "w"))
    json.dump(claude, open(os.path.join(out, "claude", "conversations.json"), "w"))
    print(f"wrote {len(search)} searches, {len(ai)} AI Mode prompts, {len(gpt)} ChatGPT and {len(claude)} Claude conversations to {out}/")


if __name__ == "__main__":
    main()
