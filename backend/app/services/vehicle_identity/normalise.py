"""
normalise.py

Text normalisation shared by the vehicle catalogue and the listing decoder. Catalogue
aliases and listing titles both go through normalise(), so a phrase in the catalogue
matches the same phrase in a title however the seller typed it.

normalise(text) → lowercase ASCII words separated by single spaces:
- unicode folded ("Citroën" → "citroen"), dashes / slashes / punctuation → spaces,
  dotted abbreviations joined ("V.W." → "vw", "R.S." → "rs"), decimals kept ("2.0");
- glued tokens split: "2.0TDI" → "2.0 tdi", "GTIMK6" → "gti mk6", "320dMSport" →
  "320 d m sport", "A3SLINE" → "a3 s line";
- canonical forms: "Mk VII" / "MK 7" / "mark 7" → "mk7", "Mk 7.5" → "mk7.5", "1.6L" →
  "1.6", "1,998 cc" → "1998cc", "140 bhp" / "140hp" → "140ps", "5 door" → "5dr",
  "face lift" / "FL" / "LCI" → "facelift", "pre-facelift" / "PFL" → "prefacelift",
  "C 220 d" → "c220 d", "4 wheel drive" → "awd";
- BMW / Mercedes model codes keep their fuel letter as its own word ("320d" → "320 d",
  "C220CDI" → "c220 cdi") so "320d" in the catalogue and "320 d" in a title agree;
- selling noise removed (ULEZ, FSH, HPI clear, long MOT, spares or repair, Cat S, prices,
  mileages, MOT dates…). NOISE_PHRASES lists them; nothing in it is a trim name.

split_glued(text, vocabulary) splits the remaining glued words ("golfgti",
"fiestast") into words of the catalogue vocabulary; the decoder calls it with the
catalogue's alias words. correct_typos(text, vocabulary, by_initial) then replaces a
misspelt word with the one catalogue word within a small edit distance ("feista" →
"fiesta"), leaving ordinary listing words alone.
"""
import re
import unicodedata
from functools import lru_cache

# Selling / condition noise. Matched as whole phrases on already-normalised text.
# Never put a word here that is (part of) a trim, model or engine name — the catalogue
# invariant tests check that normalising an alias never changes it.
NOISE_PHRASES: tuple[str, ...] = (
    "spares or repairs", "spares or repair", "spare or repair", "spares and repairs",
    "spares repairs", "spares repair", "spares", "repairable", "non runners", "non runner",
    "not running", "non starter", "no mot", "long mot", "full mot", "12 months mot", "mot",
    "full service history", "full dealer service history", "fsh", "fdsh", "fmdsh",
    "hpi clear", "hpi", "ulez compliant", "ulez free", "ulez", "caz compliant",
    "cat n", "cat s", "cat c", "cat d", "cat b", "category n", "category s", "category c",
    "category d", "no reserve", "px welcome", "px considered", "px swap", "p x", "part exchange", "swap", "swaps",
    "low miles", "low mileage", "high miles", "high mileage", "one owner", "1 owner",
    "2 owners", "warranty", "finance available", "finance", "bargain", "cheap", "must see",
    "l@@k", "wow", "stunning", "immaculate", "excellent condition", "salvage", "damaged",
    "accident damaged", "export", "trade sale", "no vat", "no offers", "drives well",
    "drives", "starts and drives", "runs and drives", "engine fault", "gearbox fault",
    "faulty", "fault", "barn find", "needs work", "light damage",
)

_DASHES_RE = re.compile(r"[‐-―−⁃﹘﹣－]")
_THOUSANDS_RE = re.compile(r"(?<=\d),(?=\d{3}(?!\d))")
_PRICE_RE = re.compile(r"[£$€]\s?\d[\d.]*\s?k?\b|\b\d+\s?(?:gbp|pounds)\b|\bono\b|\bovno\b")
_MILEAGE_RE = re.compile(r"\b\d[\d.]*\s?k?\s?(?:miles|mile|mls|mi)\b|\b\d{2,3}\s?k\b")
_MOT_KEY = r"(?:until|till|til|to|expires|expiry|expiring|due|ends|exp|valid|-)"
_MONTH = r"(?:jan|feb|mar|apr|may|jun|jul|aug|sep|sept|oct|nov|dec)[a-z]*"
# "MOT until June 2025", "MOT 06/2025", "mot feb 27": the date after MOT is not the car's
# year. A bare "MOT 2023" / "MOT 24 plate" is left alone (it may well be the car's year).
_MOT_DATE_RE = re.compile(
    r"\bmot\b(?:"
    r"(?:\s*" + _MOT_KEY + r"\b)+\s*(?:" + _MONTH + r"\s*)?(?:\d{1,2}\s*[/. ]\s*){0,2}(?:20\d{2}|\d{2})?"
    r"|\s*" + _MONTH + r"\s*(?:\d{1,2}\s*[/. ]\s*)?(?:20\d{2}|\d{2})?"
    r"|\s*\d{1,2}\s*[/. ]\s*(?:\d{1,2}\s*[/. ]\s*)?20\d{2}"
    r")?")
_ABBREV_RE = re.compile(r"\b([a-z])\.(?=[a-z]\b)")
_NON_WORD_RE = re.compile(r"[^a-z0-9.@ ]+")
_STRAY_DOT_RE = re.compile(r"(?<!\d)\.|\.(?!\d)")
_SPACES_RE = re.compile(r"\s+")

_ROMAN = {"i": 1, "ii": 2, "iii": 3, "iv": 4, "v": 5, "vi": 6, "vii": 7, "viii": 8, "ix": 9, "x": 10}

# Order matters: each step works on the output of the previous ones.
_RULES: tuple[tuple[re.Pattern, str], ...] = tuple((re.compile(p), r) for p, r in (
    # power: "140 bhp", "140hp", "140 ps", "140cv" → "140ps"; kW kept as kW
    (r"\b(\d{2,4})\s?(?:bhp|hp|ps|cv)\b", r"\1ps"),
    (r"\b(\d{2,3})\s?kw\b", r"\1kw"),
    # litres: "1.6L", "2.0 litre", "1.4ltr" → "1.6"; then "2.0tdi" → "2.0 tdi"
    (r"\b(\d\.\d)\s?(?:l|lt|ltr|litre|litres|liter|liters)\b", r"\1"),
    (r"\b(\d\.\d)(?=[a-z])", r"\1 "),
    # cc: "1998 cc" → "1998cc"
    (r"\b(\d{3,4})\s?cc\b", r"\1cc"),
    # doors: "5 door", "5-dr", "5drs" → "5dr"
    (r"\b([2-5])\s?(?:dr|drs|door|doors)\b", r"\1dr"),
    # generations: "mark 7" → "mk 7"; glued "gtimk6" → "gti mk6"; "mk6gti" → "mk6 gti"
    (r"\bmark\s?(?=(?:\d{1,2}|i{1,3}|iv|vi{0,3}|ix|x)\b)", "mk"),
    (r"(?<=[a-z0-9])(?=mk\s?(?:\d|(?:i{1,3}|iv|vi{0,3}|ix|x)\b))", " "),
    (r"\bmk\s?(\d{1,2}(?:\.5)?)(?=[a-z])", r"mk\1 "),
    # facelift
    (r"\b(?:pre\s?facelift|pre\s?fl|pfl|pre\s?lci)\b", "prefacelift"),
    (r"\b(?:face\s?lift(?:ed)?|fl|lci)\b", "facelift"),
    # drivetrain phrases
    (r"\b(?:four|4|all)\s?wheel\s?drive\b|\b4\s?x\s?4\b", "awd"),
    (r"\b(?:front)\s?wheel\s?drive\b", "fwd"),
    (r"\b(?:rear)\s?wheel\s?drive\b", "rwd"),
    # glued badge-borrowing trims: "320dmsport", "a3sline", "golfrline", "civictyper"
    (r"\b([a-z0-9.]+?)(msport|mspt|sline|rline|stline|amgline|gtline|rsline|typer)\b", r"\1 \2"),
    (r"\b(?:msport|mspt)\b", "m sport"),
    (r"\bsline\b", "s line"),
    (r"\brline\b", "r line"),
    (r"\bstline\b", "st line"),
    (r"\bamgline\b", "amg line"),
    (r"\bgtline\b", "gt line"),
    (r"\brsline\b", "rs line"),
    (r"\bnline\b", "n line"),
    (r"\bxline\b", "x line"),
    (r"\btyper\b", "type r"),
    (r"\bcoopersd\b", "cooper sd"),
    (r"\bcoopers\b", "cooper s"),
    # glued hot-hatch badges: "golfgti" → "golf gti"
    (r"\b([a-z]{3,})(gti|gtd|gte)\b", r"\1 \2"),
    # Mercedes codes: "c 220" → "c220", "c 63" → "c63" (Mercedes numbers only, so Porsche
    # "911 Turbo S 991" / "Boxster S 987" keep their trim); BMW "m 135i" → "m135i"
    (r"\b(a|b|c|e|s|g|r|v|x|cl|cla|cls|clk|gl|gla|glb|glc|gle|gls|ml|sl|slc|slk)\s"
     r"([1-6]\d[05]|35|43|45|53|55|63|65)\b(?!\s?(?:tdi|tsi|tfsi|ps|cdti|tdci|hdi|cc))", r"\1\2"),
    (r"\bm\s(\d{3}\s?[id])\b", r"m\1"),
    # code + glued trim: "320dse" → "320d se"
    (r"\b([a-z]{0,3}\d{2,3}(?:d|i|e|is|sd))(se|sport|es)\b", r"\1 \2"),
    # model code + fuel / type letter: "320d" → "320 d", "c220cdi" → "c220 cdi"
    (r"\b([a-z]{0,6}\d{2,3})(d|i|e|h|k|de|is|si|sd|td|tds|ci|li|ld|xd|cdi|cgi|bluetec|amg)\b", r"\1 \2"),
))


def _fold(text: str) -> str:
    text = unicodedata.normalize("NFKD", text)
    text = "".join(c for c in text if not unicodedata.combining(c))
    return text.replace("ß", "ss").replace("æ", "ae").replace("ø", "o").replace("đ", "d").lower()


def _roman_mk(match: re.Match) -> str:
    return "mk" + str(_ROMAN[match.group(1)])


_ROMAN_MK_RE = re.compile(r"\bmk\s?(viii|vii|vi|iv|v|iii|ii|ix|x|i)\b")
_MK_SPACE_RE = re.compile(r"\bmk\s(\d{1,2}(?:\.5)?)\b")


def _noise_pattern(phrases: tuple[str, ...]) -> re.Pattern:
    alts = sorted({_SPACES_RE.sub(" ", p.strip()) for p in phrases}, key=len, reverse=True)
    return re.compile(r"(?<![a-z0-9])(?:" + "|".join(re.escape(a) for a in alts) + r")(?![a-z0-9])")


_NOISE_RE = _noise_pattern(NOISE_PHRASES)


@lru_cache(maxsize=65536)
def normalise(text: str | None, drop_noise: bool = True) -> str:
    """The canonical form of a title, item-specific value or catalogue alias (see module doc)."""
    if not text:
        return ""
    s = _fold(str(text))
    s = _DASHES_RE.sub("-", s)
    s = s.replace("+", " plus ").replace("&", " ")
    s = _THOUSANDS_RE.sub("", s)
    if drop_noise:
        s = _PRICE_RE.sub(" ", s)
        s = _MILEAGE_RE.sub(" ", s)
    s = _ABBREV_RE.sub(r"\1", s)
    s = _ABBREV_RE.sub(r"\1", s)
    s = _NON_WORD_RE.sub(" ", s)
    s = _STRAY_DOT_RE.sub(" ", s)
    s = s.replace("@", " ") if "@@" not in s else s
    s = _SPACES_RE.sub(" ", s).strip()
    s = _ROMAN_MK_RE.sub(_roman_mk, s)
    for rx, repl in _RULES:
        s = rx.sub(repl, s)
    s = _MK_SPACE_RE.sub(r"mk\1", s)
    s = _ROMAN_MK_RE.sub(_roman_mk, s)
    if drop_noise:
        s = _MOT_DATE_RE.sub(" ", s)
        s = _NOISE_RE.sub(" ", s)
        s = s.replace("@", " ")
    return _SPACES_RE.sub(" ", s).strip()


# Words never split into catalogue words even when every piece is in the vocabulary.
_NO_SPLIT = frozenset({
    "seats", "seater", "series", "sport", "sports", "sporty", "service", "serviced", "standard",
    "estate", "hatch", "hatchback", "saloon", "coupe", "convertible", "cabriolet", "tourer",
    "touring", "manual", "automatic", "diesel", "petrol", "hybrid", "electric", "edition",
    "limited", "special", "clubsport", "motorsport", "performance", "competition", "leather",
    "heated", "alloys", "wheels", "black", "white", "silver", "metallic", "panoramic",
    "twincharger", "twincharged", "supercharger", "supercharged", "turbocharger", "turbocharged",
    "turbodiesel", "intercooler", "biturbo", "twinturbo", "crossover", "warranty", "cambelt",
    "timing", "gearbox", "clutch", "steering", "starter", "dashboard", "headlight", "headlights",
    "sunroof", "keyless", "cruise", "bluetooth", "parking", "sensors", "camera", "spares",
    "sold", "solid", "seen", "keys", "needs", "drives", "starts", "runs", "spare",
})
# Ordinary word endings never split off as a catalogue word ("twincharger" ≠ "twin" + Charger).
_NO_SPLIT_SUFFIXES = ("charger", "charged", "cooler", "diesel", "matic", "tronic", "ing", "ed")


def split_glued(text: str, vocabulary: frozenset[str], joined: dict[str, str] | None = None,
                model_words: frozenset[str] = frozenset()) -> str:
    """
    Split words that are catalogue words glued together: "golfgti" → "golf gti",
    "911gts" → "911 gts", "m140if21" → "m140 i f21", "turbos" → "turbo s" (when "turbo s"
    is an alias), "golfr" → "golf r" (a single letter only straight after a model word).
    `vocabulary` holds single catalogue words; `joined` maps a multi-word alias written
    without spaces to its spaced form. Words already known, short words and ordinary
    English words are left alone; at most three pieces, one of them ≥ 3 characters.
    """
    if not text or not vocabulary:
        return text
    joined = joined or {}
    out = []
    changed = False
    for word in text.split(" "):
        if len(word) >= 4 and word not in vocabulary and word not in _NO_SPLIT and "." not in word \
                and not (len(word) >= 7 and word.endswith(_NO_SPLIT_SUFFIXES)):
            if word in joined:
                out.append(joined[word])
                changed = True
                continue
            parts = _split_word(word, vocabulary, joined, model_words)
            if parts:
                out.extend(p if p in vocabulary else joined.get(p, p) for p in parts)
                changed = True
                continue
        out.append(word)
    return " ".join(out) if changed else text


def _split_word(word: str, vocabulary: frozenset[str], joined: dict[str, str],
                model_words: frozenset[str]) -> list[str] | None:
    def known(p: str) -> bool:
        return p in vocabulary or p in joined

    best: list[str] | None = None

    def consider(cand: list[str]):
        nonlocal best
        if max(len(p) for p in cand) < 3 and not any(c.isdigit() for c in cand[0]):
            return
        if best is None or (len(cand), -len(cand[0])) < (len(best), -len(best[0])):
            best = cand

    n = len(word)
    for i in range(n - 1, 1, -1):          # longest first piece first
        head = word[:i]
        if not known(head):
            continue
        tail = word[i:]
        if (len(tail) >= 2 and known(tail)) or (len(tail) == 1 and tail.isalpha() and head in model_words):
            consider([head, tail])
            continue
        for j in range(len(tail) - 1, 1, -1):
            a, b = tail[:j], tail[j:]
            if known(a) and ((len(b) >= 2 and known(b)) or (len(b) == 1 and b.isalpha() and a in model_words)):
                consider([head, a, b])
                break
    return best


# Ordinary listing words a typo correction must leave alone even when one edit away from
# a catalogue word ("spares" is not "sparks", "panel" is not "panda").
_NO_CORRECT = frozenset({
    "spares", "repair", "repairs", "manual", "automatic", "engine", "engines", "gearbox", "clutch",
    "starts", "drives", "driving", "driven", "miles", "mileage", "service", "history", "owner", "owners",
    "previous", "leather", "alloys", "wheels", "wheel", "black", "white", "silver", "green", "yellow",
    "colour", "color", "damage", "damaged", "salvage", "recorded", "unrecorded", "category", "light",
    "lights", "front", "behind", "still", "needs", "works", "working", "great", "condition", "excellent",
    "clean", "little", "sensor", "sensors", "parking", "cruise", "control", "warranty", "cheap", "offers",
    "offer", "swaps", "trade", "sales", "timing", "chain", "snapped", "broken", "noise", "noisy",
    "smoking", "smoke", "overheating", "gasket", "cylinder", "injector", "injectors", "faulty", "fault",
    "faults", "project", "export", "motorhome", "camper", "tipper", "dropside", "chassis", "double",
    "single", "panel", "roof", "short", "wheelbase", "seater", "seats", "doors", "model", "models",
    "years", "months", "tested", "valid", "until", "expired", "spare", "battery", "plugin", "charging",
    "cable", "steering", "power", "brakes", "brake", "suspension", "exhaust", "interior", "exterior",
    "perfect", "lovely", "beautiful", "stunning", "spec", "petrol", "diesel", "hybrid", "electric",
    "starter", "motor", "water", "pump", "leak", "leaking", "knock", "knocking", "rattle", "judder",
    "flood", "flooded", "theft", "stolen", "recovered", "rusty", "rust", "sills", "bodywork", "scratch",
    "scratches", "dents", "dent", "bumper", "bonnet", "mirror", "mirrors", "window", "windows", "screen",
    "tyres", "tyre", "rims", "turbo", "turbos", "boost", "remap", "remapped", "stage", "tuned", "lowered",
    "coilovers", "track", "racing", "rally", "trailer", "towbar", "towing", "estate", "saloon", "coupe",
    "hatch", "hatchback", "tourer", "convertible", "cabriolet", "roadster", "pickup", "minibus",
    "spoiler", "badge", "badges", "replica", "genuine", "original", "standard", "upgraded", "upgrade",
    "fitted", "fresh", "recent", "replaced", "new", "newer", "older", "first", "second", "third",
    "years", "registered", "plate", "plates", "private", "dealer", "seller", "buyer", "collection",
    "delivery", "location", "price", "priced", "reduced", "bargain", "quick", "urgent", "listing",
    "parts", "breaking", "breaker", "write", "written", "insurance", "flash", "warning", "check",
    "lamp", "codes", "error", "errors", "diagnostic", "diagnostics", "running", "runner", "runs",
    "non", "dead", "seized", "blown", "melted", "cracked", "cracks", "smell", "smells", "sound",
    "sounds", "tidy", "solid", "mint", "super", "loads", "extras", "options", "optional", "heated",
    "climate", "sat", "nav", "navigation", "camera", "reverse", "bluetooth", "keyless", "sunroof",
    "panoramic", "xenon", "lamps", "cambelt", "belts", "service", "serviced", "servicing",
    "stronic", "tiptronic", "steptronic", "multitronic", "powershift", "durashift", "sportshift",
    "easytronic", "geartronic", "speedshift", "selespeed", "sensodrive", "whine", "whines",
    "whining", "navigator", "tronic", "shifter", "paddle", "paddles",
})


def _dl_distance(a: str, b: str, limit: int) -> int:
    """Damerau–Levenshtein (optimal string alignment) distance, capped at limit + 1."""
    if abs(len(a) - len(b)) > limit:
        return limit + 1
    prev2: list[int] = []
    prev = list(range(len(b) + 1))
    for i in range(1, len(a) + 1):
        cur = [i] + [0] * len(b)
        for j in range(1, len(b) + 1):
            cost = 0 if a[i - 1] == b[j - 1] else 1
            cur[j] = min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + cost)
            if i > 1 and j > 1 and a[i - 1] == b[j - 2] and a[i - 2] == b[j - 1]:
                cur[j] = min(cur[j], prev2[j - 2] + 1)
        if min(cur) > limit:
            return limit + 1
        prev2, prev = prev, cur
    return prev[-1]


def correct_typos(text: str, vocabulary: frozenset[str], by_initial: dict[str, tuple[str, ...]]) -> str:
    """
    Replace a misspelt word with the one catalogue word it is closest to: Damerau–Levenshtein
    distance ≤ 1 for words of 5–7 letters, ≤ 2 from 8 letters ("feista" → "fiesta",
    "expresion" → "expression", "connoiseur" → "connoisseur"). Only alphabetic words not
    already in the vocabulary, sharing the first letter, and only when exactly one
    catalogue word is that close. `by_initial` maps a first letter to the vocabulary words
    (≥ 5 letters) starting with it.
    """
    if not text:
        return text
    words = text.split(" ")
    changed = False
    for i, w in enumerate(words):
        if len(w) < 5 or not w.isalpha() or w in vocabulary or w in _NO_CORRECT:
            continue
        fixed = _closest(w, by_initial.get(w[0], ()))
        if fixed:
            words[i] = fixed
            changed = True
    return " ".join(words) if changed else text


def _closest(word: str, candidates: tuple[str, ...]) -> str | None:
    limit = 2 if len(word) >= 8 else 1
    best, best_d = [], limit + 1
    for c in candidates:
        if limit == 1 and len(c) >= 8 and len(word) < 7:
            continue
        d = _dl_distance(word, c, limit)
        if d < best_d:
            best, best_d = [c], d
        elif d == best_d:
            best.append(c)
    return best[0] if best_d <= limit and len(best) == 1 else None
