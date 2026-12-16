# history-insights

Find out which of your interests actually last, using your own Google search history and your ChatGPT and Claude chats.

Most "what are you into" analyses count how often something shows up. That rewards whatever you binged last month. This project scores each topic on **durability**:
- how many months it shows up in
- whether you keep coming back to it
- whether you typed it yourself or just watched it
- how deep you went: follow-up questions, weighted by how much you wrote

Everything runs locally with the Python standard library. Nothing is sent anywhere.

## What you get

- **`score.py`**: a ranking of your topics by durability, plus when each one started, peaked and went quiet. By default it shows only topics relevant to a direction in life. `--all` adds leisure topics (clothes, cooking, movies…) and past bursts (interests that have faded).
- **`audit.py`**: how well the topic rules fit your history, and where to fix them (see [PERSONALIZE.md](PERSONALIZE.md)).
- **`patterns.py`**: the less obvious stuff:
  - questions you typed on many different days
  - gaps in your history
  - topics you look up late at night or on weekends
  - which tool each topic lives in (Google vs. ChatGPT vs. Claude)
  - how your question style changed over time
  - the month each interest first showed up

## Quick start (with fake data)

```bash
git clone <this repo> && cd history-insights
python3 -I make_sample.py sample
python3 -I parse_google.py out me=sample/takeout
python3 -I parse_chats.py out --chatgpt sample/chatgpt --claude sample/claude/conversations.json
python3 -I score.py out
python3 -I patterns.py out
```

Requires Python 3.9+. `-I` keeps Python from importing stray files from your data folders.

## Using your own data

1. **Google:** go to [takeout.google.com](https://takeout.google.com) and select only **My Activity**, in JSON format. Unzip it. You can export several accounts and pass each one with a name.
2. **ChatGPT:** Settings → Data controls → Export data. Unzip the file you're emailed.
3. **Claude:** Settings → Privacy → Export data. Download `conversations-000.zip` and unzip it.

Keep your exports **outside this folder**, then run:

```bash
python3 -I parse_google.py out phone=~/exports/takeout-phone laptop=~/exports/takeout-laptop
python3 -I parse_chats.py out --chatgpt ~/exports/chatgpt --claude ~/exports/claude/conversations.json
python3 -I score.py out
python3 -I patterns.py out
```

Then make it yours: copy `config.py` to `config_local.py` (git-ignored, so it stays private), set `TIMEZONE`, and tune the topic rules to your own life. The defaults are deliberately generic; most of the accuracy comes from adding the words, brands and names you actually search for.

**[PERSONALIZE.md](PERSONALIZE.md)** walks through it step by step, and `audit.py` shows which keywords drive each topic, what's still unlabelled, and a sample of labels to check by hand:

```bash
python3 -I audit.py out
```

## How it works

**Cleaning (`parse_google.py`)**
- Drops ads, notifications and entries with no usable text.
- Drops duplicates. Google often logs the same query twice within a few seconds, and logs AI Mode prompts under Search as well.
- **Merges each search with the pages you clicked right after it** (within 90 seconds). That's one intent, so it counts once; otherwise topics where you click through a lot look bigger than topics you mostly type. If the search matched no topic but the page did, the search takes the page's topic.
- Sends pages of restaurants and coffee shops to "local errands", even when they mention food.

**Chats (`parse_chats.py`)**
- Keeps only your own messages, and only the version of each conversation you ended up with (edited or regenerated branches are skipped).
- Drops automated chats: ones whose opening message repeats 5+ times, like a scheduled daily prompt.
- Labels every message with a topic:
  - Messages that match nothing take the chat's topic, which comes from its title, its summary, or its most common message topic.
  - A message only keeps a different topic if that topic shows up at least twice in the chat, so one stray word doesn't move it.

**Before scoring (`score.py`)**
- **Chat filler doesn't count as interest.** Replies of 3 words or fewer ("yes please", "done") still count toward how deep a conversation went, but not as entries.
- **One-off lookups are dropped.** A topic's entries count only when they cluster: 3 or more within a couple of days of each other, or activity on 2 or more nearby days. A single stray search isn't an interest. Turn it off with `--keep-oneoffs`.

**Kinds of topics**
- **Direction-relevant:** anything not flagged otherwise in `config.py`. These are shown by default.
- **Leisure:** flagged `leisure` in `config.py` (clothes, cooking, cars, entertainment, sports by default). Real interests, but about taste rather than direction.
- **Past burst:** under 15% of the topic's activity falls in your last 6 months of data, and its busiest month was over a year before that. Something you were into and moved on from.

**Durability score (`score.py`)**

```
score = 100 × (0.30 × presence + 0.20 × recurrence + 0.15 × self-started + 0.10 × volume + 0.25 × depth)
```

| Part | Meaning |
|---|---|
| presence | share of "observed" months (30+ entries) where the topic shows up |
| recurrence | came back after 2+ quiet months (twice = full marks), or stayed steady since its first active month (2+ entries), so one stray early entry can't make a topic look older |
| self-started | typed or clicked yourself vs. passively watched |
| volume | log of entry count, so a binge can't dominate |
| depth | log of follow-ups: Google AI Mode prompts in the same thread, plus chat follow-ups weighted by length (20 words = 1 unit, max 5 per message, max 20 per conversation) |

The weights, caps and every cleaning threshold are in `config.py`.

**Sensitive topics**
- Topics flagged `sensitive` in `config.py` (health, money, relationships, substances by default) are scored but hidden from printed output unless you pass `--show-sensitive`.
- Useful if you screen-share or paste results somewhere.

## Limits

- Topic labels come from keyword rules, not understanding. Expect roughly 70–80% accuracy on long, mixed chats; check a sample of your own.
- Watch for short words that match inside other words or in other senses ("eat" in "great", "flip" in "flip phone", "major" in "major discounts"). Use word boundaries (`\b`) and phrases rather than single common words.
- Topics with fewer than about 70 entries can swing several points with small changes. Read their scores loosely.
- A search is not a fact about you. People look things up out of curiosity, for school, or for friends. Read the results as "what I looked up," not "who I am."
- Only English-language Google Takeout exports are supported.
- YouTube watch history is often incomplete in Takeout.

## Privacy

Your exports and the `out/` folder contain your raw searches and messages. The `.gitignore` excludes the usual locations, but don't commit or share them. Nothing in this repo makes network requests.

## Credits

Built with help from Claude (Anthropic). MIT licensed.
