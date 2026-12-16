# Making it fit your own history

The default topic rules are deliberately generic, so out of the box they label maybe half of your searches, and not always correctly. Most of the accuracy comes from teaching the rules your own words: the brands, places, people, tools and jargon you actually search for. Plan on an hour or two.

The loop is: **run → audit → edit → run again**, until the audit looks right.

## 0. Keep your version private

```bash
cp config.py config_local.py
```

Make every edit in `config_local.py`. Anything you define there replaces the defaults, and the file is in `.gitignore`, so your personal topic lists never end up in a commit. Delete the last few lines of your copy (the `try: from config_local import *` block); they're only needed in `config.py`.

A list of the things you search for says a lot about you. Treat `config_local.py` as private, like the data itself.

## 1. Basic settings

In `config_local.py`:

- `TIMEZONE`: yours, e.g. `"America/Chicago"`. Hours, weekdays and months all depend on it.
- `WINDOW_START`: the first month to score. Start where your data gets dense; thin early years drag every score down.
- `MIN_MONTH_ENTRIES`: lower it (e.g. to 15) if you search less than about one thing a day, or most months won't count as observed.

## 2. Run the audit

```bash
python3 -I parse_google.py out me=~/exports/takeout
python3 -I parse_chats.py out --chatgpt ~/exports/chatgpt --claude ~/exports/claude/conversations.json
python3 -I audit.py out
```

`audit.py` prints four things:

1. **Coverage:** what share of your searches got a topic, and your most repeated searches that didn't.
2. **Common words among unlabelled searches.** Clusters here are topics you're missing.
3. **Which keyword pulled each topic's searches in,** with examples. This is where bad matches show up.
4. **A random sample of labels** to check by hand.

Use `--topic KEY` to look at one topic in detail.

## 3. Add the topics you're missing

Look at sections 1 and 2 of the audit. If you see a cluster, say lots of guitar models, chord names and amp brands, add a topic for it:

```python
("guitar", "Guitar & gear", set(), r"\bguitar|\bchords?\b|fender|gibson|\bamp\b|pedalboard|\bfretboard"),
```

What works best as keywords:
- **Proper nouns:** brands, products, apps, places, teams, people, books, creators you follow. These almost never match by accident.
- **Jargon** only that hobby or field uses ("fretboard", "macros", "cap rate").
- **Specific phrases** rather than single common words: `"meal prep"`, not `"meal"`.

Order matters: the first matching topic wins. Put narrow topics above broad ones. For example, a "Coffee gear" topic must come before "Nutrition" if nutrition also matches "coffee".

## 4. Fix keywords that match the wrong things

Section 3 of the audit shows which keyword pulled in each search. A common word at the top with odd examples is the classic problem:

| Problem | Example of a bad match | Fix |
|---|---|---|
| Word inside another word | `eat` matches "gr**eat**", "sw**eat**" | `\beats?\b` (whole word only) |
| Word with two meanings | `flip` matches "flip phone", "flip-flops" | `\bflip (houses?\|cars?\|items)` (say which meaning) |
| Adjective use | `major` matches "major discounts" | `\bmajor (in\|at)\b\|\bmy major\b` |
| Brand names everywhere | `brand` matches any brand you look up | `\bbranding\b\|start a brand` |
| One site, many purposes | `website` matches every "official website" | `(build\|make\|design) a website` |
| A word that's fine except in one phrase | `invest` catches "investment properties" (real estate) | `invest(?!ment propert)` (negative lookahead) |

Tips:
- `\b` marks a word boundary. Use it on short words almost always.
- `(?!...)` means "not followed by". Use it to carve out one bad phrase.
- Test a rule in Python before re-running everything:

  ```bash
  python3 -I -c "import sys; sys.path.insert(0, '.'); import common; print(common.classify('how to flip furniture'))"
  ```

## 5. Split topics that mix two different things

A topic can look like your strongest interest just because it lumps two things together. The default config already splits **Nutrition science** (what's healthy, macros) from **Cooking & recipes** (how to make it). Look for the same pattern in your own topics:

- Career: a finance track you were into, vs. searching for jobs now, vs. "what should I do with my life"
- Fitness: lifting vs. running vs. a sport you play
- Tech: tools you use vs. coding you do vs. gadgets you buy

If the examples for one topic in the audit tell two different stories, split it: make two topics with their own keywords, and put the narrower one first.

## 6. Decide what counts as a direction

The ranking shows **direction-relevant** topics by default, meaning interests that could shape what you do with your life. In `config_local.py`, give a topic the `leisure` flag if it's taste or entertainment rather than direction:

```python
("guitar", "Guitar & gear", {"leisure"}, r"..."),
```

What counts as leisure is your call. Guitar is leisure for most people and direction for a musician.

Flag topics `sensitive` (health, money, relationships, and anything else you wouldn't want on screen while screen-sharing) and they're hidden from printouts unless you pass `--show-sensitive`.

Topics you've moved on from are detected automatically as **past bursts**. If one gets flagged that you still care about, or the reverse, change `PAST_RECENT_SHARE` or `PAST_PEAK_MONTHS`.

## 7. Tune the cleaning thresholds (optional)

All in `config_local.py`:

| Setting | Default | Change it if… |
|---|---|---|
| `CLICK_MERGE_SECONDS` | 90 | You read results slowly before clicking: raise it. Set 0 to turn merging off. |
| `FILLER_MAX_WORDS` | 3 | Your short replies carry meaning ("use metric units"): lower it to 2. |
| `EPISODE_GAP_DAYS`, `EPISODE_MIN_ENTRIES` | 2, 3 | Real interests of yours are getting dropped as one-offs: loosen them. Run `score.py --keep-oneoffs` to compare. |
| `WEIGHTS` | presence .30, recurrence .20, self-started .15, volume .10, depth .25 | You care more about how deep you went than how often: raise `depth`. Keep the total at 1. |

## 8. Check you're done

Re-run the parsers, then `audit.py` and `score.py`. You're in good shape when:
- **Coverage** (audit section 1) is above about 70% of typed searches. The rest is usually errands and one-offs.
- **The top keyword** for each of your main topics is a word you'd expect.
- **The random sample** (audit section 4) is 8 or more right out of 10.
- **The ranking** doesn't contain any topic that makes you think "that's not me." If one does, look at its examples with `audit.py out --topic KEY`; it's usually one noisy keyword.

Scores for topics with fewer than about 70 entries move a lot with small changes. Don't tune the rules just to push a small topic up or down.

## Beyond keywords

Keyword rules top out at roughly 70–80% accuracy on long, mixed chats, because they match words, not meaning. If you need better than that, the next step is having a language model label each entry. That's more accurate, but it means sending your history to that model, so weigh it against the privacy reasons you're running this locally in the first place.
