"""Settings and topic rules. Edit this file to fit your own history.

Topics are matched with regular expressions, first match wins, so put specific
topics before broad ones. Flags:
  sensitive -> left out of printed results unless you pass --show-sensitive
  utility   -> errands and logistics; tagged but not ranked
  leisure   -> taste and entertainment; ranked, but shown only with --all
Anything else counts as "direction-relevant". A topic that has faded (see PAST_*) is tagged a past burst
and, like leisure, shown only with --all.
"""

TIMEZONE = "UTC"            # e.g. "Europe/Berlin"; used for hours, days and months
WINDOW_START = "2024-01"    # entries before this month are ignored when scoring
MIN_MONTH_ENTRIES = 30      # a month counts as "observed" if you started at least this many entries in it
MIN_TOPIC_ENTRIES = 20      # topics with fewer entries are not scored

# Durability score weights (must sum to 1)
WEIGHTS = {"presence": 0.30, "recurrence": 0.20, "self_started": 0.15, "volume": 0.10, "depth": 0.25}

# Depth: how much each follow-up message counts
WORDS_PER_UNIT = 20         # a 20-word follow-up = 1 unit
MAX_UNITS_PER_MESSAGE = 5   # a 100+ word message = 5 units
MAX_UNITS_PER_CHAT = 20     # one long conversation can't dominate a topic
AI_MODE_THREAD_GAP = 600    # Google AI Mode prompts less than this many seconds apart = one thread

# Cleaning
CLICK_MERGE_SECONDS = 90    # a search and the pages clicked within this many seconds = one entry (0 = off)
FILLER_MAX_WORDS = 3        # chat replies this short ("yes please", "done") add depth but don't count as entries
EPISODE_GAP_DAYS = 2        # one-off filter: same-topic entries this close together form an episode...
EPISODE_MIN_ENTRIES = 3     # ...which counts if it has this many entries or spans 2+ days; lone lookups are dropped
PAST_RECENT_MONTHS = 6      # past burst: under PAST_RECENT_SHARE of a topic's activity in the last N months...
PAST_RECENT_SHARE = 0.15
PAST_PEAK_MONTHS = 12       # ...and its busiest month more than this many months before your latest data

# Pages of places to eat or drink count as local errands, even when they mention food
RESTAURANT = r"restaurant|\bmenus?\b|online ordering|coffee (house|shop)s?|bakery|\bcafe\b|\b(food|breakfast|brunch|lunch|dinner|pizza|sushi|tacos?|coffee) near me"

# Chats whose opening message repeats this many times are treated as automated (scheduled prompts) and dropped
AUTOMATED_REPEATS = 5

SCHOOL = r"\b(homework|exams?|midterms?|quiz(zes)?|syllabus|lectures?|professor|textbook|problem sets?|lab reports?|study guide|calculus|linear algebra|essay outline|citation format|office hours|gpa calculator)\b"

TOPICS = [
    # key,            label,                                 flags,           regex
    ("health",        "Health & medical questions",          {"sensitive"},   r"\bsymptoms?\b|\bdoctor\b|\bpain\b|\binjur|\ballerg|\bacne\b|\brash\b|\bskin\b|medication|prescription|blood (test|work)|headache|\bfever\b|infection|\bdentist|\btherap"),
    ("substances",    "Alcohol & other substances",          {"sensitive"},   r"\balcohol|\bbeer\b|\bwine\b|hangover|cocktail|cannabis|marijuana|nicotine|\bvape|\bdrugs?\b"),
    ("relationships", "Dating & relationships",              {"sensitive"},   r"\bdating\b|relationship|girlfriend|boyfriend|break ?up|\bcrush\b|first date"),
    ("money",         "Personal money & investing",          {"sensitive"},   r"\bbudget|credit (card|score)|bank account|\binvest|\bstocks?\b|\betf\b|retirement|\b401k\b|\broth ira\b|crypto|\bloans?\b|tax return|savings account"),
    ("fitness",       "Fitness & training",                  set(),           r"\bworkout|\bgym\b|strength training|\blifting\b|\bsquat|bench press|deadlift|\brunning\b|marathon|\b5k\b|\b10k\b|cycling|\bswim|cardio|\byoga\b|stretching"),
    ("cooking",       "Cooking & recipes",                   {"leisure"},     r"\brecipes?\b|meal prep|\bcook(s|ing|ed)?\b|\bbak(e|es|ing|ed)\b|how to make|what can i make|air fr(y|yer|ier)|\boven\b|\bgrill(ed|ing)?\b|marinade|\bseasoning|\bspices?\b|cast iron|skillet|breakfast ideas"),
    ("nutrition",     "Nutrition science",                   set(),           r"calories|\bprotein\b|\bmacros\b|\bdiet\b|nutrition|healthy (food|snack|meal)|\bis .* healthy\b|good for you|\bfiber\b|\bcarbs\b"),
    ("career",        "Career & jobs",                       set(),           r"\bcareer|\bjobs?\b|internship|\bresume\b|cover letter|job interview|\bsalar(y|ies)\b|linkedin|recruiter"),
    ("education",     "College & admissions",                set(),           r"\bcollege\b|universit|admission|acceptance rate|scholarship|\bmajor in\b|\bdegree\b|tuition|transfer student"),
    ("business",      "Business ideas & side projects",      set(),           r"startup|business (idea|plan)|side hustle|entrepreneur|\bllc\b|marketing|pricing|e-?commerce|shopify|dropship|freelanc"),
    ("real_estate",   "Real estate & housing",               set(),           r"real estate|mortgage|\brent(al)?\b|apartment|zillow|realtor|propert(y|ies)|landlord|\blease\b"),
    ("tech",          "AI, coding & tech",                   set(),           r"\bai\b|chatgpt|\bclaude\b|\bllm|python|javascript|coding|programming|github|\bapi\b|database|software|\blaptop\b|\bphone\b"),
    ("philosophy",    "Philosophy & big questions",          set(),           r"philosoph|stoic|meaning of life|existential|\bethics\b"),
    ("science",       "Science & history curiosity",         set(),           r"\bspace\b|universe|black hole|biology|evolution|\bhistory\b|how does .* work"),
    ("entertainment", "Movies, TV, music & games",           {"leisure"},     r"\bmovie|\btv show|netflix|episode|season \d|trailer|\balbum|\bsongs?\b|playlist|concert|video game|\bgaming\b"),
    ("sports",        "Sports",                              {"leisure"},     r"\bnfl\b|\bnba\b|\bmlb\b|soccer|football|basketball|baseball|\bufc\b|olympics"),
    ("fashion",       "Clothes & style",                     {"leisure"},     r"\boutfit|\bshoes\b|sneakers|jacket|\bjeans\b|\bwatch(es)?\b|cologne|perfume|\bstyle\b"),
    ("cars",          "Cars",                                {"leisure"},     r"\bcars?\b|\bengine\b|horsepower|\bmpg\b|\bsedan\b|\bsuv\b"),
    ("travel",        "Travel",                              {"utility"},     r"\bflights?\b|\bhotel|airbnb|vacation|itinerary|passport|airport"),
    ("local",         "Local places & errands",              {"utility"},     r"near me|restaurant|open now|\bhours\b|\bmenu\b|directions|weather|grocery"),
    ("apps",          "Apps & accounts",                     {"utility"},     r"\blog ?in\b|password|settings|delete (my )?account|\bdownload\b|\bupdate\b"),
    ("definitions",   "Word meanings",                       {"utility"},     r"\bmeaning\b|definition|synonym|how to pronounce"),
]

# A query counts as "doing" (planning or acting) rather than reading about something if it matches this
DOING = r"how (do|to|should|can|much|long|many) |\bcost|\bprice|\bbuy\b|for sale|\bstart|set ?up|\bsell|\bbuild|\bmake\b|\bplan\b|calculator|\bvs\.?\b|review|apply|requirements|tutorial|step.by.step|beginner|\bguide\b|\bshould i\b|\bcan i\b"

# Your own version: copy this file to config_local.py and edit that copy. Anything defined there replaces
# the settings above. config_local.py is in .gitignore, so your personal topics never get uploaded.
try:
    from config_local import *  # noqa: F401,F403
except ImportError:
    pass
