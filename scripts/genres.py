import re

MAX_GENRES = 5
FALLBACK = ["other"]

_RULES = [
    ("sci-fi", [
        r"\bscience fiction\b", r"\butopias?\b", r"\bdystopi",
        r"\binterplanetary\b", r"\btime travel\b",
    ]),
    ("horror", [
        r"\bhorror\b", r"\bghost stories\b", r"\bvampires?\b",
        r"\bgothic (fiction|novels?|tales|romances?)\b", r"\boccult fiction\b",
    ]),
    ("romance", [
        r"\bromance\b(?! (languages?|philology|literature))",
        r"\blove stories\b", r"\bcourtship\b",
    ]),
    ("mystery", [
        r"\bdetective\b", r"\bmystery (fiction|stories|novels?)\b",
    ]),
    ("thriller", [
        r"\bthrillers?\b", r"\bespionage\b", r"\bspies\b", r"\bsuspense\b",
    ]),
    ("fantasy", [
        r"\bfantasy\b", r"\barthurian\b", r"\bwizards?\b", r"\bdragons?\b",
    ]),
    ("historical", [
        r"\bhistorical (fiction|romances?|novels?|stories)\b",
        r"\bhistory\b.*--\s*fiction\b",
    ]),
    ("adventure", [
        r"\badventure", r"\bpirates?\b", r"\bsea stories\b", r"\bwestern stories\b",
    ]),
    ("tragedy", [r"\btraged(y|ies)\b"]),
    ("comedy", [r"\bcomed(y|ies)\b", r"\bhumou?r\b", r"\bsatire\b"]),
    ("drama", [r"\bdrama\b", r"\bplays\b"]),
    ("children", [r"\bjuvenile\b", r"\bchildren'?s?\b", r"\bfairy tales?\b"]),
    ("short-stories", [r"\bshort stories\b"]),
    ("poetry", [r"\bpoetry\b", r"\bpoems\b"]),
    ("biography", [r"\bbiograph", r"\bdiaries\b", r"\bmemoirs?\b"]),
    ("history", [r"\bhistory\b(?!.*\bfiction\b)"]),
    ("philosophy", [r"\bphilosoph"]),
    ("religion", [r"\breligio", r"\bbible\b", r"\bchristian", r"\btheolog", r"\bsermons\b"]),
    ("science", [
        r"\bscience\b(?! fiction)", r"\bphysics\b", r"\bchemistry\b",
        r"\bbiology\b", r"\bastronomy\b", r"\bevolution\b",
    ]),
    ("travel", [r"\btravel\b", r"\bvoyages and travels\b"]),
    ("essays", [r"\bessays\b"]),
    ("politics", [r"\bpolitic", r"\bgovernment\b"]),
    ("fiction", [r"\bfiction\b", r"\bnovels?\b", r"(?<!short )\bstories\b"]),
]

_COMPILED = [
    (genre, re.compile("|".join(f"(?:{p})" for p in patterns), re.IGNORECASE))
    for genre, patterns in _RULES
]


def map_genres(subjects: list) -> list:
    found = set()
    for subject in subjects:
        for genre, rx in _COMPILED:
            if rx.search(subject):
                found.add(genre)

    ordered = [genre for genre, _ in _COMPILED if genre in found][:MAX_GENRES]
    return ordered or list(FALLBACK)