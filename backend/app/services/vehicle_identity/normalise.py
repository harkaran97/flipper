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
catalogue's alias words.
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
_MOT_DATE_RE = re.compile(
    r"\bmot\b(?:\s*(?:until|till|til|to|expires|expiry|due|ends|exp|valid|-)\b)*\s*"
    r"(?:(?:jan|feb|mar|apr|may|jun|jul|aug|sep|sept|oct|nov|dec)[a-z]*\s*)?"
    r"(?:\d{1,2}\s*[/. ]\s*)?(?:\d{1,2}\s*[/. ]\s*)?(?:20\d{2}|\d{2})?")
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
    (r"\b([a-z]{0,6}\d{2,3})(d|i|e|h|is|si|sd|td|tds|ci|li|ld|xd|cdi|cgi|bluetec|amg)\b", r"\1 \2"),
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
})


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
        if len(word) >= 4 and word in vocabulary and word not in model_words and word not in _NO_SPLIT:
            # a glued "model + badge" alias ("golfr"): split it so the model is found too
            parts = _split_word(word, vocabulary, joined, model_words)
            if parts and parts[0] in model_words and len(parts) == 2:
                out.extend(parts)
                changed = True
                continue
        if len(word) >= 4 and word not in vocabulary and word not in _NO_SPLIT and "." not in word:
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
        if max(len(p) for p in cand) < 3:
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
