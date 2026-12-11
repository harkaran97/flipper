"""
decoder.py

Turns a messy UK listing title (plus optional eBay item specifics and hints) into a
VehicleIdentity by matching it against the vehicle catalogue (catalogue/, schema.py).

decode(title, specifics=None, make_hint=None, model_hint=None, year_hint=None,
       catalogue=None) -> VehicleIdentity

Order of work: make → model → generation (alias) → trim → generation (year, broken by
trim / engine; in a changeover year the likeliest one is set as `generation` and all of
them kept in `generation_candidates`, which compare() still treats as ambiguous; with
no year, a trim or engine found in only one generation) → engine facts (cc, fuel, power) → transmission / drivetrain / body /
year. Structured item specifics win over title text, except where the title is more
specific (eBay "Model: Golf" with title "Golf R" → trim R; specifics "Trim: GTI" with
title "GTI Clubsport" → Clubsport).

Trim rules:
- an alias match inside a longer alias match is dropped, so badge-borrowing trims beat
  the badge they contain ("R-Line" never decodes as R, "M Sport" never as an M car);
- a performance badge followed by "replica", "look", "wheels", "kit"… is ignored;
- trims vetoed by their excludes phrases, or impossible for the known generation / year,
  are dropped;
- of what is left a performance trim beats a standard trim (an M340i listed as
  "M340i M Sport" is an M340i), then the longest alias wins (special editions over the
  base performance trim), then the higher tier;
- an equipment pack ("Pepper pack"), a fuel / engine-technology word ("Multijet") or a
  body variant ("Multispace") loses to any other trim, a gearbox word ("Tiptronic") to
  everything;
- an excludes phrase next to a veto word or inside a negation doesn't exclude ("A3 S
  line … RS3 grille" stays S line);
- with no trim alias, an engine that only one trim has ("2.0 TSI 300 4Motion" → Golf R)
  decides the trim, then a bare number after the model or engine ("Sportage 1.7 CRDi 2"
  → grade 2, "Qashqai 360").

Make / model rules (no make word): a model alias unique to one make; on a tie between
makes the model whose trims the text names, then the earliest; an ordinary-word or
number model ("Transit", "308") only with a supporting trim, generation, engine,
make-specific engine technology ("TDCi") or, for numbers, a year in range. A BMW code
names its series ("220d" → 2 Series). Words are spell-corrected against the catalogue
first ("Feista" → Fiesta).

Every compiled structure is built once per catalogue and cached; decoding is regex
scans over one short string.
"""
import logging
import re
from dataclasses import dataclass, field

from app.services.vehicle_identity.identity import VehicleIdentity
from app.services.vehicle_identity.normalise import correct_typos, normalise, split_glued
from app.services.vehicle_identity.schema import Engine, Generation, Make, Model, Trim

logger = logging.getLogger(__name__)

_BOUND_L = r"(?<![a-z0-9])(?<!\d\.)"
_BOUND_R = r"(?![a-z0-9])(?!\.\d)"
_CURRENT_YEAR_MAX = 2027

# Words that, right after a performance badge, mean the car is not that model.
_PERF_VETO_RE = re.compile(
    r"\s(?:replica|rep|look|looks|lookalike|look alike|wannabe|style|styled|styling|wheels|wheel|"
    r"alloys|alloy|rims|kit|bodykit|body kit|bumper|bumpers|seats|seat|spoiler|badge|badges|badged|"
    r"grille|grill|conversion|converted|clone|exhaust|front end|interior|steering|mirrors|"
    r"skirts|splitter|diffuser|decals|stickers|engine swap|swap)(?![a-z0-9])")
# A badge preceded by these words is not the car either ("GTI-look", "with GTI wheels").
_PERF_VETO_BEFORE_RE = re.compile(r"(?:\bfake|\breplica|\brep|\bwith|\blike|\bfaux)\s$")
# Negations: the next three words name what the car is NOT ("not a real Cooper S",
# "non AMG E63", "ST line non RS"). Perf badges and excludes phrases there don't count.
_NEGATION_RE = re.compile(
    r"\b(?:not|non|isnt|isn t|is not|never|fake|faux|wannabe)\b"
    r"(?:\s(?:a|an|the|real|genuine|proper|actual|original|factory|true))*\s"
    r"((?:[a-z0-9.]+\s?){1,3})")


def _negated_spans(text: str) -> list[tuple[int, int]]:
    return [(m.start(1), m.end(1)) for m in _NEGATION_RE.finditer(text)]


# Model aliases too common in ordinary English to infer the make from on their own.
_COMMON_WORDS = frozenset({
    "up", "one", "fox", "note", "leaf", "swift", "jazz", "panda", "puma", "ka", "life", "sport",
    "ion", "go", "move", "city", "cross", "star", "space", "image", "cube", "spark", "soul",
    "pride", "eclipse", "ascent", "fusion", "galaxy", "edge", "explorer", "venue", "bolt",
    "bravo", "uno", "seven", "phantom", "ghost", "wraith", "dawn", "spectre", "discovery",
    "defender", "pace", "commander", "compass", "journey", "legacy", "outback", "adam", "combo",
    "master", "model", "mini", "smart", "escort", "probe", "cougar", "ranger", "rapid", "born",
    "fun", "eos", "beetle", "nova", "prima", "stream", "trafic", "transit", "vision", "zest",
    "quest", "mustang", "hunter", "monarch", "royale", "classic", "estate", "coupe", "van",
    "convertible", "cabrio", "cabriolet", "roadster", "hatch", "hatchback", "saloon", "tourer",
    "touring", "sportback", "avant", "spider", "spyder", "volante", "targa", "pickup", "pick up",
    "electric", "hybrid", "diesel", "petrol", "turbo", "sport", "sports", "gt", "gti", "gts", "evo",
    "evolution",
})

_YEAR_RE = re.compile(r"(?<![a-z0-9.])(19[89]\d|20[0-2]\d)(?![a-z0-9]|\.\d)")
_BARE_PLATE_RE = re.compile(
    r"(?<![a-z0-9.])(\d{2})(?![a-z0-9]|\.\d)(?!\s(?:speed|spd|sp|door|doors|dr|seat|seats|seater|month|months|"
    r"mth|mths|valve|v|k|miles|mile|owner|owners|keys|key|stamps|services|years|yrs|days|inch|in|mpg|ps|bhp|hp|"
    r"plus|x|percent|reg|plate)\b)")
_PLATE_RE = re.compile(r"(?<![a-z0-9.])(\d{2})\s?(?:reg|plate)(?![a-z0-9])")
_LITRES_RE = re.compile(r"(?<![a-z0-9.])([0-7]\.\d{1,2})(?![\d.])")
_CC_RE = re.compile(r"(?<![a-z0-9.])(\d{3,4})cc(?![a-z0-9])")
_PS_RE = re.compile(r"(?<![a-z0-9.])(\d{2,4})ps(?![a-z0-9])")
_KW_RE = re.compile(r"(?<![a-z0-9.])(\d{2,3})kw(?![a-z0-9])")


def _phrase_re(phrases) -> re.Pattern | None:
    alts = sorted({p for p in phrases if p}, key=lambda p: (-len(p), p))
    if not alts:
        return None
    return re.compile(_BOUND_L + "(?:" + "|".join(re.escape(a) for a in alts) + ")" + _BOUND_R)


def _words_re(*phrases: str) -> re.Pattern:
    return _phrase_re([normalise(p, drop_noise=False) for p in phrases])


_FUEL_WORDS: dict[str, re.Pattern] = {
    "plugin-hybrid": _words_re("plug in hybrid", "plugin hybrid", "phev", "plug in", "e hybrid",
                               "ehybrid", "tfsi e", "gte", "recharge", "outlander phev"),
    "hybrid": _words_re("hybrid", "self charging", "hev", "mhev", "mild hybrid"),
    "electric": _words_re("electric", "ev", "bev", "e golf", "egolf", "all electric"),
    "lpg": _words_re("lpg", "bi fuel", "bifuel", "autogas"),
    "diesel": _words_re(
        "diesel", "tdi", "tdci", "cdi", "crdi", "crdi", "hdi", "bluehdi", "e hdi", "dci", "cdti",
        "d4d", "d 4d", "jtd", "jtdm", "multijet", "ecoblue", "bluetec", "sdv6", "tdv6", "sdv8",
        "tdv8", "td4", "sd4", "ed4", "td5", "td6", "i dtec", "idtec", "dtec", "skyactiv d",
        "crd", "dti", "vcdi", "ddis", "di d", "gtd", "tdi cr", "bluedci", "blue dci", "tdci",
        "bitdi", "bi tdi", "cdt", "cdti", "td4", "crdi", "jtd", "ctdi", "i ctdi"),
    "petrol": _words_re(
        "petrol", "unleaded", "tsi", "tfsi", "fsi", "ecoboost", "vtec", "i vtec", "ivtec",
        "vvti", "vvt i", "puretech", "tce", "mpi", "vti", "thp", "multiair", "t jet", "tjet",
        "skyactiv g", "gdi", "t gdi", "tgdi", "kompressor", "cgi", "cvvt", "vvt"),
}
# BMW / Mercedes / generic model codes carry the fuel: "320 d", "c220 cdi", "118 i".
_CODE_FUEL_RE = re.compile(
    r"(?<![a-z0-9.])[a-z]{0,6}\d{2,3} (d|i|e|h|is|si|sd|td|tds|ci|li|ld|xd|cdi|cgi|bluetec)(?![a-z0-9])")
# a fuel letter straight after the engine size: "2.0d", "2.4 D", "2.5 TD", "2.5DID", "2.5i"
_LITRE_FUEL_RE = re.compile(r"(?<![\d.])[0-7]\.\d (d|td|tds|tdi|did|di d|crd|cdt|dt|i)(?![a-z0-9])")
_CODE_FUEL = {"d": "diesel", "sd": "diesel", "td": "diesel", "tds": "diesel", "xd": "diesel",
              "ld": "diesel", "cdi": "diesel", "bluetec": "diesel", "i": "petrol", "is": "petrol",
              "si": "petrol", "ci": "petrol", "li": "petrol", "cgi": "petrol",
              "e": "plugin-hybrid", "h": "hybrid"}

_TRANS_AUTO_RE = _words_re(
    "automatic", "auto", "dsg", "s tronic", "stronic", "tiptronic", "steptronic", "cvt", "pdk",
    "dct", "powershift", "edc", "7g tronic", "9g tronic", "g tronic", "7g", "9g", "multitronic",
    "semi auto", "semi automatic", "sportshift", "auto box", "xtronic", "e cvt", "speedshift",
    "selespeed", "dualogic", "easytronic", "sensodrive", "ags", "amt", "paddle shift", "sst", "tc sst",
    "geartronic", "durashift", "mmt", "ecvt", "ivt", "dsg auto")
_TRANS_MANUAL_RE = _words_re("manual", "6 speed manual", "5 speed manual", "6spd manual")

_DRIVE_RES = {
    "awd": _words_re("awd", "4wd", "4motion", "quattro", "xdrive", "4matic", "all4", "4x4",
                     "q4", "4 motion", "4matic plus", "all wheel drive", "sh awd", "e four",
                     "haldex", "4 wd"),
    "rwd": _words_re("rwd", "rear wheel drive"),
    "fwd": _words_re("fwd", "front wheel drive"),
}

_BODY_RES = (
    ("convertible", _words_re("convertible", "cabriolet", "cabrio", "roadster", "spider", "spyder",
                              "drophead", "soft top", "softtop", "volante")),
    ("estate", _words_re("estate", "touring", "avant", "sportwagon", "sports wagon", "tourer",
                         "sports tourer", "variant", "kombi", "sw", "shooting brake", "sportbrake",
                         "sport brake", "wagon", "allroad", "sports tourer")),
    ("coupe", _words_re("coupe", "gran coupe", "fastback")),
    ("saloon", _words_re("saloon", "sedan", "limousine")),
    ("hatchback", _words_re("hatchback", "hatch", "sportback", "3dr", "5dr")),
    ("mpv", _words_re("mpv", "people carrier", "7 seater", "seven seater")),
    ("suv", _words_re("suv", "crossover", "off roader")),
    ("pickup", _words_re("pickup", "pick up", "double cab", "crew cab")),
    ("van", _words_re("panel van", "van", "combi van")),
)

_SPEC_BODY = (
    ("convertible", ("convertible", "cabriolet", "roadster")), ("estate", ("estate", "tourer", "wagon")),
    ("coupe", ("coupe",)), ("saloon", ("saloon", "sedan")), ("hatchback", ("hatchback", "hatch")),
    ("mpv", ("mpv", "people carrier", "minivan")), ("suv", ("suv", "4x4", "off road", "crossover")),
    ("pickup", ("pick up", "pickup")), ("van", ("van",)),
)


# ── Compiled catalogue ────────────────────────────────────────────────────────

@dataclass
class _Match:
    start: int
    end: int
    text: str
    owners: list = field(default_factory=list)
    in_model: bool = False        # the phrase is (inside) the model name itself


@dataclass
class _ModelIndex:
    model: Model
    gen_re: re.Pattern | None
    gen_phrases: dict[str, list[int]]
    trim_re: re.Pattern | None
    trim_phrases: dict[str, list[int]]
    trim_raw: list[tuple[re.Pattern, int]]
    trim_excludes: list[re.Pattern | None]
    engines: list[tuple[Engine, frozenset[str], frozenset[int]]]  # engine, gen slugs, trim idx
    engine_re: re.Pattern | None
    engine_phrases: dict[str, list[int]]
    excludes_re: re.Pattern | None


class _Index:
    """Everything the decoder needs from one catalogue, compiled once."""

    def __init__(self, makes: tuple[Make, ...]):
        self.makes = makes
        make_phrases: dict[str, list[int]] = {}
        self.model_res: list[re.Pattern | None] = []
        self.model_phrases: list[dict[str, list[int]]] = []
        self.model_excludes: list[list[re.Pattern | None]] = []
        self.model_eff_len: list[dict[str, int]] = []
        global_model: dict[str, set[tuple[int, int]]] = {}
        make_codes: list[dict[str, set[int]]] = []
        code_strength: dict[str, int] = {}
        global_codes: dict[str, set[tuple[int, int]]] = {}
        vocab: set[str] = set()
        joined_src: set[str] = set()
        for mi, make in enumerate(makes):
            for p in _alias_phrases(make.aliases, make.name, make.slug):
                make_phrases.setdefault(p, []).append(mi)
                vocab.update(p.split())
            phrases: dict[str, list[int]] = {}
            excl: list[re.Pattern | None] = []
            codes: dict[str, set[int]] = {}
            for oi, model in enumerate(make.models):
                for p in _model_alias_phrases(model):
                    phrases.setdefault(p, []).append(oi)
                    global_model.setdefault(p, set()).add((mi, oi))
                    vocab.update(p.split())
                excl.append(_phrase_re(normalise(x, drop_noise=False) for x in model.excludes))
                for p, strength in _code_phrases(model).items():
                    code_strength[p] = max(code_strength.get(p, 0), strength)
                    codes.setdefault(p, set()).add(oi)
                    global_codes.setdefault(p, set()).add((mi, oi))
                for p in _model_vocab(model):
                    vocab.update(p.split())
                    joined_src.add(p)
                joined_src.update(_alias_phrases(model.aliases, model.name, model.slug))
            prefixes = sorted(_alias_phrases(make.aliases, make.name, make.slug), key=len, reverse=True)
            eff = {}
            for p in phrases:
                pre = next((x for x in prefixes if p.startswith(x + " ")), None)
                eff[p] = len(p) - len(pre) - 1 if pre else len(p)
            self.model_eff_len.append(eff)
            self.model_res.append(_phrase_re(phrases))
            self.model_phrases.append(phrases)
            self.model_excludes.append(excl)
            make_codes.append(codes)
        self.make_re = _phrase_re(make_phrases)
        self.all_model_phrases = {p: sorted(o) for p, o in global_model.items()}
        self.all_model_re = _phrase_re(self.all_model_phrases)
        self.make_phrases = make_phrases
        # make inference from a model alias: unique make, not an ordinary English word
        infer: dict[str, tuple[tuple[int, int | None], int]] = {}
        for p, owners in global_model.items():
            mks = {m for m, _ in owners}
            if len(mks) == 1 and len(p) >= 3 and p not in _COMMON_WORDS and not p.isdigit():
                infer[p] = (next(iter(owners)) if len(owners) == 1 else (next(iter(mks)), None), 4)
        for p, owners in global_codes.items():
            if len(owners) == 1 and p not in infer:
                infer[p] = (next(iter(owners)), code_strength[p])
        self.infer = infer
        self.infer_re = _phrase_re(self.infer)
        # model inference within a make from a code-like trim / engine / generation alias
        self.make_codes = [{p: (next(iter(o)), code_strength[p]) for p, o in c.items() if len(o) == 1}
                           for c in make_codes]
        self.make_codes_re = [_phrase_re(c) for c in self.make_codes]
        self.vocab = frozenset(w for w in vocab if (len(w) >= 2 and not w.isdigit()) or (w.isdigit() and len(w) >= 3))
        by_initial: dict[str, list[str]] = {}
        for w in sorted(self.vocab | {w for p in make_phrases for w in p.split()}):
            if len(w) >= 5 and w.isalpha():
                by_initial.setdefault(w[0], []).append(w)
        self.typo_vocab = {k: tuple(v) for k, v in by_initial.items()}
        self.joined = {p.replace(" ", ""): p for p in joined_src if " " in p and len(p.replace(" ", "")) >= 3}
        self.model_words = frozenset(w for p in global_model for w in p.split() if len(w) >= 2)
        self._models: dict[tuple[int, int], _ModelIndex] = {}

    def model_index(self, mi: int, oi: int) -> _ModelIndex:
        key = (mi, oi)
        cached = self._models.get(key)
        if cached is None:
            cached = _compile_model(self.makes[mi].models[oi])
            self._models[key] = cached
        return cached

    def text(self, raw) -> str:
        if raw is None:
            return ""
        return correct_typos(split_glued(normalise(str(raw)), self.vocab, self.joined, self.model_words),
                             self.vocab, self.typo_vocab)


_GLUED_CODE_RE = re.compile(r"([a-z]{2,3})(\d{1,3})")


def _model_alias_phrases(model: Model) -> list[str]:
    """A model's alias phrases plus spaced forms of glued codes: 'xc60' → 'xc 60', 'cx5' → 'cx 5'."""
    out = _alias_phrases(model.aliases, model.name, model.slug)
    for p in list(out):
        m = _GLUED_CODE_RE.fullmatch(p)
        if m:
            spaced = f"{m.group(1)} {m.group(2)}"
            if spaced not in out:
                out.append(spaced)
    return out


def _alias_phrases(aliases, name: str, slug: str, min_len: int = 1) -> list[str]:
    out = []
    for a in (*aliases, name, slug.replace("-", " ")):
        if not a or a.startswith("re:"):
            continue
        p = normalise(a, drop_noise=False)
        if len(p) >= min_len and p not in out:
            out.append(p)
    return out


def _is_code(p: str) -> bool:
    return any(c.isdigit() for c in p) and any(c.isalpha() for c in p) and not p.startswith("mk") \
        and not re.fullmatch(r"\d\.\d( [a-z]+)*", p) and not re.fullmatch(r"\d+(ps|kw|cc|dr)", p)


def _code_phrases(model: Model) -> dict[str, int]:
    """Code-like trim / engine / generation phrases ('320 d', 'm135 i', 'c220', 'e90') with
    their strength as model evidence: trim alias 3, generation alias 2, engine phrase 1."""
    out: dict[str, int] = {}

    def add(p, strength):
        if out.get(p, 0) < strength:
            out[p] = strength

    for t in model.trims:
        for p in _alias_phrases(t.aliases, t.name, t.slug):
            if _is_code(p):
                add(p, 3)
        for e in t.engines:
            for p in _alias_phrases(e.aliases, e.label, ""):
                if _is_code(p):
                    add(p, 1)
    for g in model.generations:
        for p in _alias_phrases(g.aliases, g.name, g.slug):
            if _is_code(p) and len(p) >= 3:
                add(p, 2)
        for e in g.engines:
            for p in _alias_phrases(e.aliases, e.label, ""):
                if _is_code(p):
                    add(p, 1)
    return out


def _best_owner(found: list[tuple[str, tuple, int]]):
    """(phrase, owner, strength) hits → (phrase, owner) of the strongest evidence, or None
    when different owners tie at the top."""
    if not found:
        return None
    score: dict = {}
    for f in found:
        st, n = score.get(f[1], (0, 0))
        score[f[1]] = (max(st, f[2]), n + 1)
    ranked = sorted(score.items(), key=lambda kv: kv[1], reverse=True)
    if len(ranked) > 1 and ranked[0][1] == ranked[1][1]:
        return None
    owner = ranked[0][0]
    phrase = max((f for f in found if f[1] == owner), key=lambda f: (f[2], len(f[0])))[0]
    return phrase, owner


def _model_vocab(model: Model) -> list[str]:
    out = []
    for g in model.generations:
        out.extend(_alias_phrases(g.aliases, g.name, g.slug))
        for e in g.engines:
            out.extend(p for p in _alias_phrases(e.aliases, e.label, "") if _is_code(p))
    for t in model.trims:
        out.extend(_alias_phrases(t.aliases, t.name, t.slug))
        for e in t.engines:
            out.extend(p for p in _alias_phrases(e.aliases, e.label, "") if _is_code(p))
    return out


_NUMBERISH_RE = re.compile(r"[\d ]+|\d{1,2}v|\d\.\d( \d{1,2}v)?")


def _compile_model(model: Model) -> _ModelIndex:
    gen_phrases: dict[str, list[int]] = {}
    for gi, g in enumerate(model.generations):
        slug = g.slug if "-" not in g.slug else ""
        for p in _alias_phrases(g.aliases, g.name, slug, min_len=2):
            gen_phrases.setdefault(p, []).append(gi)
    trim_phrases: dict[str, list[int]] = {}
    trim_raw: list[tuple[re.Pattern, int]] = []
    trim_excludes: list[re.Pattern | None] = []
    for ti, t in enumerate(model.trims):
        # the trim's name / slug count as aliases too, except bare numbers and valve counts
        # ("75", "16v": a "16v" Clio trim aliased "clio 16v" must not fire on every "1.2 16v")
        explicit = _alias_phrases(t.aliases, "", "")
        phrases = explicit + [p for p in _alias_phrases((), t.name, t.slug)
                              if p not in explicit and not _NUMBERISH_RE.fullmatch(p)]
        for p in phrases:
            trim_phrases.setdefault(p, []).append(ti)
        for a in t.aliases:
            if a.startswith("re:"):
                try:
                    trim_raw.append((re.compile(a[3:]), ti))
                except re.error:
                    logger.warning("bad trim regex %r in %s", a, model.slug)
        trim_excludes.append(_phrase_re(normalise(x, drop_noise=False) for x in t.excludes))
    # engines: trims' and generations' engines, deduplicated by value
    engines: list[tuple[Engine, set[str], set[int]]] = []
    seen: dict[Engine, int] = {}

    def add(e: Engine, gens: set[str], trim_i: int | None):
        i = seen.get(e)
        if i is None:
            seen[e] = i = len(engines)
            engines.append((e, set(), set()))
        engines[i][1].update(gens)
        if trim_i is not None:
            engines[i][2].add(trim_i)

    for g in model.generations:
        for e in g.engines:
            add(e, {g.slug}, None)
    for ti, t in enumerate(model.trims):
        for e in t.engines:
            add(e, set(t.generations), ti)
    engine_phrases: dict[str, list[int]] = {}
    for ei, (e, _, _) in enumerate(engines):
        for p in _alias_phrases(e.aliases, e.label, ""):
            if len(p) >= 2:
                engine_phrases.setdefault(p, []).append(ei)
    return _ModelIndex(
        model=model,
        gen_re=_phrase_re(gen_phrases), gen_phrases=gen_phrases,
        trim_re=_phrase_re(trim_phrases), trim_phrases=trim_phrases, trim_raw=trim_raw,
        trim_excludes=trim_excludes,
        engines=[(e, frozenset(g), frozenset(t)) for e, g, t in engines],
        engine_re=_phrase_re(engine_phrases), engine_phrases=engine_phrases,
        excludes_re=_phrase_re(normalise(x, drop_noise=False) for x in model.excludes),
    )


_INDEXES: dict[int, tuple[tuple[Make, ...], _Index]] = {}


def _index(catalogue) -> _Index:
    if catalogue is None:
        from app.services.vehicle_identity.catalogue import all_makes
        catalogue = all_makes()
    cached = _INDEXES.get(id(catalogue))
    if cached is not None and cached[0] is catalogue:
        return cached[1]
    if not isinstance(catalogue, tuple):
        catalogue = tuple(catalogue)
        cached = _INDEXES.get(id(catalogue))
        if cached is not None and cached[0] is catalogue:
            return cached[1]
    idx = _Index(catalogue)
    _INDEXES[id(catalogue)] = (catalogue, idx)
    return idx


def warm_up(catalogue=None) -> None:
    """Compile the catalogue (and every model) now instead of on the first decode."""
    idx = _index(catalogue)
    for mi, make in enumerate(idx.makes):
        for oi in range(len(make.models)):
            idx.model_index(mi, oi)


# ── Matching helpers ──────────────────────────────────────────────────────────

def _find(rx: re.Pattern | None, phrases: dict, text: str) -> list[_Match]:
    """Every alias match, overlapping ones included (the longest at each start position):
    'land rover discovery sport' yields both 'land rover discovery' and 'discovery sport'."""
    if rx is None or not text:
        return []
    out = []
    pos = 0
    search = rx.search
    while True:
        m = search(text, pos)
        if m is None:
            return out
        out.append(_Match(m.start(), m.end(), m.group(0), list(phrases.get(m.group(0), ()))))
        nxt = text.find(" ", m.start() + 1)
        if nxt < 0:
            return out
        pos = nxt + 1


def _drop_contained(matches: list[_Match]) -> list[_Match]:
    """Drop matches lying inside a longer match ('r' inside 'r line')."""
    out = []
    for m in matches:
        if any(o is not m and o.start <= m.start and m.end <= o.end and (o.end - o.start) > (m.end - m.start)
               for o in matches):
            continue
        out.append(m)
    return out


def _drop_overlapped(matches: list[_Match]) -> list[_Match]:
    """Of two partly overlapping matches keep the one reaching further right: in
    'golf r line' the alias 'golf r' loses to 'r line'."""
    out = []
    for m in matches:
        if any(o is not m and o.start > m.start and o.start < m.end < o.end for o in matches):
            continue
        out.append(m)
    return out


def _covered(spans: list[tuple[int, int]], start: int, end: int) -> bool:
    return any(s <= start and end <= e for s, e in spans)


# ── Specifics ─────────────────────────────────────────────────────────────────

def _specifics_dict(specifics) -> dict[str, str]:
    if not specifics:
        return {}
    if isinstance(specifics, list):
        pairs = []
        for a in specifics:
            if isinstance(a, dict):
                v = a.get("value")
                if v is None and isinstance(a.get("values"), list) and a["values"]:
                    v = a["values"][0]
                pairs.append((a.get("name", ""), v))
    elif isinstance(specifics, dict):
        pairs = list(specifics.items())
    else:
        return {}
    out = {}
    for k, v in pairs:
        if v is None:
            continue
        if isinstance(v, (list, tuple)):
            v = v[0] if v else None
            if v is None:
                continue
        sv = str(v).strip()
        if not sv or sv.lower() in ("unknown", "none", "n/a", "na", "-", "not specified", "does not apply",
                                    "other", "0"):
            continue
        out[str(k).strip().lower().replace("_", " ")] = sv
    return out


def _get(spec: dict, *names: str) -> str | None:
    for n in names:
        if n in spec:
            return spec[n]
    return None


def _spec_year(value) -> int | None:
    if value is None:
        return None
    m = re.search(r"(19[89]\d|20[0-2]\d)", str(value))
    return int(m.group(1)) if m else None


def _spec_cc(value) -> int | None:
    if value is None:
        return None
    s = str(value).lower().replace(",", "").strip()
    m = re.search(r"(\d{3,4})\s*(?:cc|cm3|cm)?\b", s)
    if m and "." not in s[: m.start() + 1] and 500 <= int(m.group(1)) <= 8500:
        return int(m.group(1))
    m = re.search(r"(\d(?:\.\d)?)\s*(?:l|litre|liter|ltr)?\b", s)
    if m:
        litres = float(m.group(1))
        if 0.6 <= litres <= 8.5:
            return int(round(litres * 1000))
    return None


def _spec_fuel(value) -> str | None:
    if not value:
        return None
    f = str(value).lower()
    if "plug" in f or "phev" in f:
        return "plugin-hybrid"
    if "hybrid" in f:
        return "hybrid"
    if "electric" in f or f.strip() in ("ev", "bev"):
        return "electric"
    if "lpg" in f or "bi-fuel" in f or "bi fuel" in f or "autogas" in f:
        return "lpg"
    if "diesel" in f:
        return "diesel"
    if "petrol" in f or "gasoline" in f or "unleaded" in f:
        return "petrol"
    return None


def _spec_transmission(value) -> str | None:
    if not value:
        return None
    s = str(value).lower()
    if "semi" in s or "auto" in s or any(k in s for k in ("dsg", "cvt", "tronic", "pdk", "dct")):
        return "automatic"
    if "manual" in s:
        return "manual"
    return None


def _spec_power(value) -> int | None:
    if not value:
        return None
    s = str(value).lower().replace(",", "")
    m = re.search(r"(\d{2,4})\s*kw", s)
    if m:
        return int(round(int(m.group(1)) * 1.36))
    m = re.search(r"(\d{2,4})", s)
    if m and 30 <= int(m.group(1)) <= 1600:
        return int(m.group(1))
    return None


def _spec_drive(value) -> str | None:
    if not value:
        return None
    s = str(value).lower()
    if any(k in s for k in ("4wd", "awd", "4x4", "all", "four")):
        return "awd"
    if "rwd" in s or "rear" in s:
        return "rwd"
    if "fwd" in s or "front" in s:
        return "fwd"
    return None


def _spec_body(value) -> str | None:
    if not value:
        return None
    s = str(value).lower()
    for body, words in _SPEC_BODY:
        if any(w in s for w in words):
            return body
    return None


# ── Decoder ───────────────────────────────────────────────────────────────────

def decode(title: str | None, specifics: dict | list | None = None, make_hint: str | None = None,
           model_hint: str | None = None, year_hint: int | None = None, catalogue=None) -> VehicleIdentity:
    """
    The VehicleIdentity of one listing. `specifics` is eBay's localizedAspects list
    ([{name, value}]) or a {name: value} dict; hints are used only when the title and
    specifics say nothing. `catalogue` (a sequence of Make) defaults to the full catalogue.
    """
    idx = _index(catalogue)
    spec = _specifics_dict(specifics)
    ident = VehicleIdentity()
    ev = ident.evidence

    title_n = idx.text(title)
    sp_model_n = idx.text(_get(spec, "model"))
    sp_trim_n = idx.text(" ".join(v for v in (
        _get(spec, "trim"), _get(spec, "model variant", "variant", "sub model", "submodel", "derivative"))
        if v))
    hint_n = idx.text(model_hint)

    pre_year = _spec_year(_get(spec, "year", "registration year", "year of manufacture", "model year"))
    if not pre_year and year_hint:
        try:
            pre_year = int(year_hint) if 1980 <= int(year_hint) <= _CURRENT_YEAR_MAX else None
        except (TypeError, ValueError):
            pre_year = None

    # make
    mi, make_text = _decode_make(idx, spec, title_n, sp_model_n, hint_n, make_hint)
    oi, model_text = None, None
    if mi is None:
        mi, oi, model_text = _infer_make_model(idx, (sp_model_n, title_n, hint_n), pre_year)
        if mi is not None:
            make_text = "inferred from " + model_text
    if mi is None:
        _fill_generic(ident, spec, title_n, year_hint, [])
        return ident
    make = idx.makes[mi]
    ident.make = make.slug
    ev["make"] = make_text or make.name

    # model
    if oi is None:
        oi, model_text = _decode_model(idx, mi, (sp_model_n, title_n, hint_n), pre_year)
    if oi is None:
        _fill_generic(ident, spec, title_n, year_hint, [])
        return ident
    cm = idx.model_index(mi, oi)
    model = cm.model
    ident.model = model.slug
    ev["model"] = model_text

    _decode_within_model(ident, cm, spec, title_n, sp_model_n, sp_trim_n, hint_n, year_hint, idx, mi, oi)
    return ident


def _decode_make(idx: _Index, spec: dict, title_n: str, sp_model_n: str, hint_n: str,
                 make_hint: str | None) -> tuple[int | None, str | None]:
    """
    The make named in the specifics, else the title, else the hint. With several make
    words, a make whose model also decodes (its excludes honoured) wins, then the earliest
    word: "BMW Mini Cooper" → MINI, "Fiat 500 Abarth 595" → Abarth, "SEAT Leon Cupra" →
    SEAT. A make word right after another make's model that has it as a trim is that
    trim, not the make: "Leon Cupra 290" → SEAT.
    """
    sp_make = _get(spec, "make", "manufacturer", "brand")
    model_texts = (sp_model_n, title_n, hint_n)
    for text in (idx.text(sp_make) if sp_make else "", title_n, idx.text(make_hint) if make_hint else ""):
        if not text:
            continue
        matches = _drop_contained(_find(idx.make_re, idx.make_phrases, text))
        if text is title_n and len(matches) > 1:
            # "Fiat 500 Lounge Abarth replica": a make word next to a veto word / negation
            negated = _negated_spans(text)
            kept = [m for m in matches if not (_PERF_VETO_RE.match(text, m.end) or
                                               any(s <= m.start < e for s, e in negated))]
            matches = kept or matches
        if not matches:
            continue
        best = None
        for m in matches:
            for mk in m.owners:
                has_model = _decode_model(idx, mk, model_texts)[0] is not None
                key = (has_model, -m.start, len(m.text))
                if best is None or key > best[0]:
                    best = (key, mk, m.text)
        if best and text is title_n and not sp_make:
            other = _make_word_is_trim(idx, text, matches)
            if other is not None:
                return other
        if best:
            return best[1], best[2]
    return None, None


def _make_word_is_trim(idx: _Index, text: str, make_matches: list[_Match]) -> tuple[int, str] | None:
    """('leon cupra') → SEAT when the only make words follow a SEAT model whose trims
    include them, and no make word comes before that model."""
    if idx.all_model_re is None:
        return None
    first_make = min(m.start for m in make_matches)
    make_words = {m.text for m in make_matches}
    for mm in _find(idx.all_model_re, idx.all_model_phrases, text):
        if mm.start > first_make:
            break
        for mi, oi in mm.owners:
            if mi in {o for m in make_matches for o in m.owners}:
                continue
            cm = idx.model_index(mi, oi)
            if any(w in cm.trim_phrases for w in make_words):
                return mi, f"{idx.makes[mi].name} (from {mm.text})"
    return None


def _infer_make_model(idx: _Index, texts, year: int | None = None) -> tuple[int | None, int | None, str | None]:
    """Make (and model) from a model alias or code-like phrase unique to one make; a model
    name shared by two makes ("Leon": SEAT and Cupra) is settled by the year and the trims."""
    for text in texts:
        if not text or idx.infer_re is None:
            continue
        found = [(m.group(0),) + idx.infer[m.group(0)] for m in idx.infer_re.finditer(text)]
        best = _best_owner(found)
        if best:
            phrase, (mi, oi) = best
            return mi, oi, phrase
        if found and len({f[1][0] for f in found}) == 1:
            return found[0][1][0], None, found[0][0]
        if found:
            # different makes tie: the model whose trims the text also names, then the earliest
            top = max(f[2] for f in found)
            tied = [f for f in found if f[2] == top]

            def support(f):
                mi, oi = f[1]
                if oi is None:
                    return 0
                return sum(1 for m in _trim_matches(idx.model_index(mi, oi), text) if not m.in_model)
            pick = max(tied, key=lambda f: (support(f), -tied.index(f)))
            return pick[1][0], pick[1][1], pick[0]
        if not found and idx.all_model_re is not None:
            hits = [m for m in _find(idx.all_model_re, idx.all_model_phrases, text)
                    if len(m.text) >= 3 and m.text not in _COMMON_WORDS and not m.text.isdigit()]
            owners = {o for m in hits for o in m.owners}
            if 1 < len(owners) <= 4:
                y = year or _rough_year(text, [(m.start, m.end) for m in hits])
                fit = [o for o in owners if _model_fits_year(idx.makes[o[0]].models[o[1]], y)] or list(owners)
                if len(fit) > 1:
                    scored = [(len(_trim_matches(idx.model_index(*o), text)), o) for o in fit]
                    top = max(sc for sc, _ in scored)
                    fit = [o for sc, o in scored if sc == top]
                if len(fit) == 1:
                    mi, oi = fit[0]
                    return mi, oi, next(m.text for m in hits if fit[0] in m.owners)
        if not found:
            hit = _corroborated_common_model(idx, text)
            if hit:
                return hit
    return None, None, None


# Engine technology names used by one maker group: they corroborate an ordinary-word model
# ("transit tipper 2.4 tdci" is a Ford).
_VAG = ("volkswagen", "audi", "seat", "skoda", "cupra")
_PSA = ("peugeot", "citroen", "ds")
_FCA = ("fiat", "abarth", "alfa-romeo", "jeep", "lancia")
_TECH_MAKES = {
    "tdci": ("ford",), "ecoboost": ("ford",), "duratorq": ("ford",), "duratec": ("ford",), "ecoblue": ("ford",),
    "tdi": _VAG, "tsi": _VAG, "tfsi": _VAG, "bluemotion": _VAG, "dsg": _VAG,
    "cdti": ("vauxhall",), "ecotec": ("vauxhall",), "ecoflex": ("vauxhall",),
    "hdi": _PSA, "bluehdi": _PSA, "blue hdi": _PSA, "e hdi": _PSA, "puretech": _PSA, "vti": _PSA, "thp": _PSA,
    "dci": ("renault", "nissan", "dacia"), "tce": ("renault", "dacia", "nissan"),
    "crdi": ("hyundai", "kia"), "t gdi": ("hyundai", "kia"),
    "d4d": ("toyota",), "d 4d": ("toyota",), "vvti": ("toyota",), "vvt i": ("toyota",),
    "multijet": _FCA, "multiair": _FCA, "jtd": _FCA, "jtdm": _FCA, "t jet": _FCA,
    "vtec": ("honda",), "i vtec": ("honda",), "i dtec": ("honda",), "skyactiv": ("mazda",),
    "cdi": ("mercedes-benz",), "bluetec": ("mercedes-benz",), "di d": ("mitsubishi",), "did": ("mitsubishi",),
    "ddis": ("suzuki",), "vcdi": ("chevrolet",), "sdv6": ("land-rover",), "tdv6": ("land-rover",),
}
_TECH_RE = re.compile(r"(?<![a-z0-9])(" + "|".join(sorted(map(re.escape, _TECH_MAKES), key=len, reverse=True))
                      + r")(?![a-z0-9])")


def _tech_makes(text: str) -> set[str]:
    return {mk for m in _TECH_RE.finditer(text) for mk in _TECH_MAKES[m.group(1)]}


# a number followed by one of these is a quantity, not a model name ("500 miles")
_UNIT_AFTER_RE = re.compile(r"\s?(?:miles|mile|mi|k|cc|ps|bhp|hp|kw|mpg|kg|nm|lbs|quid|pounds|ono|owners|"
                            r"km|reg|plate|watt|w|v|volt|amp|ah|mm|cm|in|inch|litre|litres|l)\b")


def _corroborated_common_model(idx: _Index, text: str) -> tuple[int, int, str] | None:
    """A model named by an ordinary word ("Jazz", "Ranger") counts when the text also has
    one of that model's generation aliases or distinctive trims ("jazz mkiv", "ranger xl")."""
    picks = set()
    for m in _find(idx.all_model_re, idx.all_model_phrases, text):
        number = m.text.isdigit() and len(m.text) >= 3 and not _YEAR_RE.fullmatch(m.text) \
            and not _UNIT_AFTER_RE.match(text, m.end) and not text[:m.start].endswith(("£", "£ "))
        if not number and (m.text not in _COMMON_WORDS or m.text in _BODY_WORDS or len(m.text) < 3
                           or len(m.owners) != 1):
            continue
        year = _rough_year(text, [(m.start, m.end)]) if number else None
        for mi, oi in m.owners:
            cm = idx.model_index(mi, oi)
            if _find(cm.gen_re, cm.gen_phrases, text) or any(
                    t.text not in _COMMON_WORDS and not t.in_model for t in _trim_matches(cm, text)) or (
                    any(_distinctive_engine_phrase(e.text) or not re.fullmatch(r"[\d. ]+", e.text)
                        for e in _engine_matches(cm, text))) or (
                    number and year and _model_fits_year(cm.model, year)) or (
                    idx.makes[mi].slug in _tech_makes(text)):
                picks.add((mi, oi, m.text))
    if len(picks) > 1 and any(p[2].isdigit() for p in picks):
        # "308 2016": a number model whose years fit beats one that only shares the number
        y = _rough_year(text, [])
        fit = {p for p in picks if not y or _model_fits_year(idx.makes[p[0]].models[p[1]], y)}
        picks = fit or picks
    return next(iter(picks)) if len(picks) == 1 else None


_GEN_SOFT_WORDS = frozenset({"coupe", "crossover", "cabriolet", "convertible", "estate", "hatchback", "saloon",
                             "tourer", "roadster", "sportback", "grand sport", "sports tourer"})
_BODY_WORDS = frozenset({
    "convertible", "cabriolet", "cabrio", "coupe", "estate", "saloon", "hatch", "hatchback", "tourer",
    "touring", "roadster", "spider", "spyder", "van", "pickup", "pick up", "mpv", "suv", "sportback",
    "shooting brake", "limousine", "wagon", "combi", "kombi", "sw",
})


def _model_fits_year(model: Model, year: int | None) -> bool:
    return year is None or not model.generations or any(_gen_years_ok(g, year) for g in model.generations)


def _rough_year(text: str, skip: list[tuple[int, int]]) -> int | None:
    for m in _YEAR_RE.finditer(text):
        if not _covered(skip, m.start(1), m.end(1)):
            return int(m.group(1))
    return None


def _word_prefixes(phrase: str) -> list[str]:
    words = phrase.split(" ")
    return [" ".join(words[:k]) for k in range(len(words) - 1, 0, -1)]


def _model_cands(matches, excl, text: str) -> list:
    return [(oi, m) for m in matches for oi in m.owners if not _excluded(excl[oi], text)]


def _excluded(ex: re.Pattern | None, text: str) -> bool:
    """An exclude phrase counts unless negated or next to a veto word ("500 Abarth replica")."""
    if ex is None:
        return False
    negated = _negated_spans(text)
    return any(not (_PERF_VETO_RE.match(text, x.end()) or _PERF_VETO_BEFORE_RE.search(text[:x.start()])
                    or any(s <= x.start() < e for s, e in negated))
               for x in ex.finditer(text))


def _decode_model(idx: _Index, mi: int, texts, year: int | None = None) -> tuple[int | None, str | None]:
    """
    The model of make `mi` named in the first of `texts` that names one. Of several
    candidates: one whose generations cover the year beats one that doesn't ("Aygo X
    2015" is an Aygo, not the 2022 Aygo X), a body word ("Cabriolet") or a year-like
    alias ("2008") loses to a real model name, then the model whose trims explain the
    other words ("DB7 Vantage"), then the longest alias, then the earliest.
    """
    rx, phrases, excl = idx.model_res[mi], idx.model_phrases[mi], idx.model_excludes[mi]
    eff = idx.model_eff_len[mi]
    models = idx.makes[mi].models
    for text in texts:
        if not text:
            continue
        found = _find(rx, phrases, text)
        cands = _model_cands(_drop_contained(found), excl, text)
        if not cands:
            continue
        y = year or _rough_year(text, [(c[1].start, c[1].end) for c in cands])
        if y and not any(_model_fits_year(models[oi], y) for oi, _ in cands):
            # "Aygo X 2015": the longer alias names a later model, the shorter one fits the
            # year (even though it excludes the longer phrase: that model did not exist yet)
            cands += [(oi, _Match(m.start, m.start + len(p), p, phrases[p], m.in_model))
                      for m in found for p in _word_prefixes(m.text) if p in phrases
                      for oi in phrases[p] if _model_fits_year(models[oi], y)]
        if len({oi for oi, _ in cands}) > 1:
            y = year or _rough_year(text, [(c[1].start, c[1].end) for c in cands])

            def explains(c):
                cm = idx.model_index(mi, c[0])
                return any(o[1].text in cm.trim_phrases for o in cands if o[0] != c[0] and o[1] is not c[1])
            best = max(cands, key=lambda c: (_model_fits_year(models[c[0]], y), c[1].text not in _BODY_WORDS,
                                             not _YEAR_RE.fullmatch(c[1].text), explains(c),
                                             eff.get(c[1].text, len(c[1].text)), -c[1].start))
        else:
            best = max(cands, key=lambda c: (eff.get(c[1].text, len(c[1].text)), -c[1].start))
        return best[0], best[1].text
    # a glued "model + badge" word ("golfr", "polgti"): the model alias starts the word
    for text in texts:
        if not text:
            continue
        for word in text.split(" "):
            if len(word) < 4 or word in phrases:
                continue
            for p, owners in phrases.items():
                if len(p) >= 3 and " " not in p and word.startswith(p) and len(word) > len(p):
                    rest = word[len(p):]
                    for oi in owners:
                        if rest in idx.model_index(mi, oi).trim_phrases:
                            return oi, p
    # a code-like trim / engine / generation phrase unique to one model ("320 d", "c220");
    # for BMW a bare model code names its series ("220d" → 2 Series) unless a longer
    # phrase names a body line ("320d gt")
    crx, codes = idx.make_codes_re[mi], idx.make_codes[mi]
    for text in texts:
        if not text:
            continue
        best = _best_owner([(m.group(0),) + codes[m.group(0)] for m in crx.finditer(text)]) \
            if crx is not None else None
        bmw = _bmw_series(idx, mi, text, year) if idx.makes[mi].slug == "bmw" else None
        if bmw and not (best and len(best[0].replace(" ", "")) > len(bmw[1].replace(" ", ""))):
            return bmw
        if best:
            return best[1], best[0]
    return None, None


_BMW_CODE_RE = re.compile(r"(?<![a-z0-9])(m?)([1-8])(\d{2}) ?(d|i|e|xe|is|ci|sd|td|li|ti|tds|tdi)(?![a-z0-9])")


def _bmw_series(idx: _Index, mi: int, text: str, year: int | None) -> tuple[int, str] | None:
    """The model of a BMW code: the plain "N Series" unless the code exists only on one of
    that series' other body lines (Active Tourer, Gran Coupe…) that fits the year."""
    m = _BMW_CODE_RE.search(text)
    if not m:
        return None
    series, code = m.group(2), m.group(0).replace(" ", "")
    y = year or _rough_year(text, [(m.start(), m.end())])
    models = idx.makes[mi].models
    family = [oi for oi, o in enumerate(models) if o.slug == f"{series}-series" or o.slug.startswith(f"{series}-series-")]
    if not family:
        return None
    base = next((oi for oi in family if models[oi].slug == f"{series}-series"), None)

    def has(oi):
        cm = idx.model_index(mi, oi)
        return code in cm.trim_phrases or code in cm.engine_phrases
    fits = [oi for oi in family if _model_fits_year(models[oi], y)] or family
    owners = [oi for oi in fits if has(oi)]
    if base in fits and (base in owners or not owners):
        return base, m.group(0)
    if len(owners) == 1:
        return owners[0], m.group(0)
    if base is not None and (base in fits or not y):
        return base, m.group(0)
    return (fits[0], m.group(0)) if len(fits) == 1 else None


def _gen_years_ok(g: Generation, year: int | None) -> bool:
    return year is None or g.years[0] <= year <= g.years[1]


def _trim_ok(t: Trim, gen: str | None, year: int | None) -> bool:
    if gen and t.generations and gen not in t.generations:
        return False
    if year and t.years and not (t.years[0] <= year <= t.years[1]):
        return False
    return True


def _engine_ok(e: Engine, gens: frozenset[str], gen: str | None, year: int | None,
               gen_years: tuple[int, int] | None = None) -> bool:
    if gen and gens and gen not in gens:
        return False
    if year and e.years and not (e.years[0] <= year <= e.years[1]):
        return False
    if not year and gen_years and e.years and (e.years[1] < gen_years[0] or e.years[0] > gen_years[1]):
        return False
    return True


def _is_perf(t: Trim) -> bool:
    return t.perf_badge or t.performance in ("hot", "super")


def _trim_matches(cm: _ModelIndex, text: str, model_rx: re.Pattern | None = None,
                  model_phrases: dict | None = None, vetoed_slugs: set | None = None) -> list[_Match]:
    """
    Trim alias matches in `text` after containment, veto words, negations and excludes.
    Matches inside the model's own name ('350z' for a 350Z base trim) are flagged
    in_model. A performance trim named next to a veto word or inside a negation is
    vetoed everywhere in the text ("John Cooper Works JCW conversion"); its slug is added
    to `vetoed_slugs` when given.
    """
    if not text:
        return []
    model_spans = [(m.start, m.end) for m in _find(model_rx, model_phrases or {}, text)] if model_rx else []
    negated = _negated_spans(text)
    matches = _find(cm.trim_re, cm.trim_phrases, text)
    for rx, ti in cm.trim_raw:
        for m in rx.finditer(text):
            matches.append(_Match(m.start(), m.end(), m.group(0), [ti]))
    matches = _drop_overlapped(_drop_contained(matches))
    trims = cm.model.trims
    vetoed: set[str] = set()
    for m in matches:
        if _PERF_VETO_RE.match(text, m.end) or _PERF_VETO_BEFORE_RE.search(text[:m.start]) or \
                any(s <= m.start < e for s, e in negated):
            vetoed.update(trims[ti].slug for ti in m.owners if _is_perf(trims[ti]))
    if vetoed_slugs is not None:
        vetoed_slugs |= vetoed
    out = []
    for m in matches:
        owners = []
        for ti in m.owners:
            if trims[ti].slug in vetoed and _is_perf(trims[ti]):
                continue
            ex = cm.trim_excludes[ti]
            if _excluded(ex, text):
                continue
            owners.append(ti)
        if owners:
            out.append(_Match(m.start, m.end, m.text, owners, _covered(model_spans, m.start, m.end)))
    return out


def _pick_trim(cm: _ModelIndex, matches: list[_Match], gen: str | None, year: int | None,
               gen_candidates: tuple[str, ...]) -> tuple[int | None, str | None]:
    trims = cm.model.trims
    cands = [(ti, m) for m in matches for ti in m.owners]
    if not cands:
        return None, None

    def fits(ti):
        t = trims[ti]
        if gen_candidates and not gen and t.generations and not set(t.generations) & set(gen_candidates):
            return False
        return _trim_ok(t, gen, year)

    fitting = [c for c in cands if fits(c[0])]
    if not fitting:
        fitting = [c for c in cands if _trim_ok(trims[c[0]], gen, None)] or cands
    ti, m = max(fitting, key=lambda c: (not c[1].in_model, -_soft_trim(c[1].text, trims[c[0]]),
                                         trims[c[0]].perf_badge, _is_perf(trims[c[0]]),
                                         trims[c[0]].performance == "warm", len(c[1].text), trims[c[0]].tier,
                                         (trims[c[0]].years or (0, 0))[0], -c[1].start))
    return ti, m.text


_NUMBER_WORDS = {1: "one", 2: "two", 3: "three", 4: "four", 5: "five"}
# a number straight after the model name or the engine size ("Sportage 2", "1.6 CRDi 2",
# "Qashqai 360", "ZR 1.4 105", "Model S 85", "Daily 35S13")
_AFTER_ENGINE_RE = re.compile(r"(?<![a-z0-9.])[0-7]\.\d{1,2}(?: [a-z][a-z-]*){0,2} ((\d{1,3})[a-z]?(?:\d{1,3})?)(?![a-z0-9.])")
_NOT_A_GRADE_RE = re.compile(r" (?:dr|door|doors|seat|seats|seater|speed|spd|sp|owner|owners|keys|key|months?|"
                             r"years?|yrs|k|miles|valve|v|ps|bhp|hp|kw|cc|mpg|reg|plate|previous|prev|wd|x\d)(?![a-z])")


def _number_trim(cm: _ModelIndex, text: str, model_rx, model_phrases, gen: str | None,
                 year: int | None) -> tuple[int | None, str | None]:
    """A grade or version written as a bare number: the model's trim whose slug, number
    word or alias carries that number ("grade-2", "three", "zr 105", "85d", "35s")."""
    if not text:
        return None, None
    tokens = []
    for m in _find(model_rx, model_phrases, text):
        nxt = re.match(r" ((\d{1,3})[a-z]?(?:\d{1,3})?)(?![a-z0-9.])", text[m.end:])
        if nxt:
            tokens.append((nxt.group(1), int(nxt.group(2)), m.end + nxt.end()))
    for m in _AFTER_ENGINE_RE.finditer(text):
        tokens.append((m.group(1), int(m.group(2)), m.end()))
    trims = cm.model.trims
    for tok, n, end in tokens:
        if _NOT_A_GRADE_RE.match(text, end) or _YEAR_RE.fullmatch(tok):
            continue
        hits = set()
        for ti, t in enumerate(trims):
            if not _trim_ok(t, gen, year) or _is_perf(t) or tok.endswith("v"):
                continue
            nums = {int(x) for a in t.aliases if not a.startswith("re:") for x in re.findall(r"\d+", a)}
            slug_num = re.match(r"(?:grade-)?(\d+)", t.slug)
            if (slug_num and int(slug_num.group(1)) == n and (tok.isdigit() or tok.startswith(t.slug))) \
                    or t.slug == _NUMBER_WORDS.get(n) or (tok.isdigit() and n >= 10 and nums == {n}):
                hits.add(ti)
        if len({trims[ti].slug for ti in hits}) == 1:
            return min(hits), tok
    return None, None


_BODY_VARIANT_WORDS = frozenset({"multispace", "combi", "kombi", "lwb", "swb", "mwb", "high roof", "low roof"})
_PACK_WORDS = frozenset({"pack", "package", "kit", "pk", "packs"})


def _soft_trim(text: str, trim: Trim) -> int:
    """How weak a trim phrase is as the car's grade: 2 for a gearbox word ("Tiptronic"),
    1 for an equipment pack ("Pepper pack"), a fuel / engine technology word ("Multijet",
    "Diesel") or a body variant ("Multispace"), else 0. Weaker phrases lose to any other."""
    if _TRANS_AUTO_RE.fullmatch(text) or text.split(" ")[0] in ("tiptronic", "steptronic", "dsg", "auto"):
        return 2
    words = text.split(" ")
    packs = any(f"{text} {w}" in trim.aliases for w in _PACK_WORDS)     # "pepper" of "pepper pack"
    if words[-1] in _PACK_WORDS or packs or text in _BODY_VARIANT_WORDS:
        return 1
    if any(rx.fullmatch(text) for rx in _FUEL_WORDS.values()):
        return 1
    return 0


def _distinctive_engine_phrase(p: str) -> bool:
    """An engine phrase that can name a trim: has a power figure or code, not just '2.0 tsi'."""
    rest = re.sub(r"\d\.\d|\b\d{1,2}v\b", " ", p)
    return any(c.isdigit() for c in rest)


def _engine_matches(cm: _ModelIndex, text: str) -> list[_Match]:
    return _drop_contained(_find(cm.engine_re, cm.engine_phrases, text))


def _decode_within_model(ident: VehicleIdentity, cm: _ModelIndex, spec: dict, title_n: str,
                         sp_model_n: str, sp_trim_n: str, hint_n: str, year_hint: int | None,
                         idx: _Index, mi: int, oi: int) -> None:
    ev = ident.evidence
    model = cm.model
    gens = model.generations
    trims = model.trims

    # spans of the title taken by model / trim / engine words (years inside them are not years)
    taken: list[tuple[int, int]] = [(m.start, m.end) for m in _find(idx.model_res[mi], idx.model_phrases[mi], title_n)
                                    if oi in m.owners]

    # year
    year = _spec_year(_get(spec, "year", "registration year", "year of manufacture", "model year",
                           "date of 1st registration", "date of first registration"))
    if year:
        ev["year"] = "specifics"
    # generation alias
    gen_i = None
    rough_year = _rough_year(title_n, taken)
    for text in (sp_trim_n, sp_model_n, _get_norm(idx, spec, "generation", "series", "platform"),
                 title_n, hint_n):
        found = _find(cm.gen_re, cm.gen_phrases, text)
        # a body-style alias ("Puma coupe" = Mk1) yields to a mark or code alias
        found = [m for m in found if m.text not in _GEN_SOFT_WORDS] or found
        if found:
            gis = {gi for m in found for gi in m.owners}
            gy = year or rough_year
            fits = [gi for gi in gis if gy is None or _gen_years_ok(gens[gi], gy)]
            if not fits and gy and not any(ch.isdigit() for m in found for ch in m.text):
                continue            # a word alias the year contradicts ("Insignia Grand Sport 2009")
            choice = [gi for gi in gis if year is None or _gen_years_ok(gens[gi], year)] or list(gis)
            if len(choice) > 1:
                longest = max(found, key=lambda m: len(m.text))
                choice = [gi for gi in longest.owners if gi in choice] or choice
            if len(choice) == 1:
                gen_i = choice[0]
                ev["generation"] = max(found, key=lambda m: len(m.text)).text
                taken.extend((m.start, m.end) for m in found if text is title_n)
                break
    gen = gens[gen_i].slug if gen_i is not None else None

    # trim matches (structured first)
    sp_text = " ".join(t for t in (sp_trim_n, sp_model_n) if t)
    mrx, mph = idx.model_res[mi], idx.model_phrases[mi]
    title_vetoed: set[str] = set()
    title_matches = _trim_matches(cm, title_n, mrx, mph, title_vetoed)
    sp_matches = []
    for m in _trim_matches(cm, sp_text, mrx, mph):
        owners = [t for t in m.owners if trims[t].slug not in title_vetoed]
        if owners:
            sp_matches.append(_Match(m.start, m.end, m.text, owners, m.in_model))
    taken.extend((m.start, m.end) for m in title_matches)
    eng_title = _engine_matches(cm, title_n)
    taken.extend((m.start, m.end) for m in eng_title)

    if not year:
        year = _title_year(title_n, taken)
        if year:
            ev["year"] = "title"
    if not year and year_hint:
        try:
            y = int(year_hint)
        except (TypeError, ValueError):
            y = 0
        if 1980 <= y <= _CURRENT_YEAR_MAX:
            year = y
            ev["year"] = "hint"
    ident.year = year

    if gen_i is not None and year and not _gen_years_ok(gens[gen_i], year):
        # alias says one generation, year says another: trust the alias but flag it
        ev["generation_conflict"] = f"{gens[gen_i].slug} vs {year}"

    year_cands = tuple(g.slug for g in gens if year and _gen_years_ok(g, year)) if gen is None else ()

    ti, trim_text = _pick_trim(cm, sp_matches, gen, year, year_cands)
    trim_src = "specifics"
    t_ti, t_text = _pick_trim(cm, title_matches, gen, year, year_cands)
    if ti is None:
        ti, trim_text, trim_src = t_ti, t_text, "title"
    elif t_ti is not None and t_ti != ti and trims[t_ti].slug != trims[ti].slug:
        # the title is more specific when its trim phrase contains the specifics' phrase
        if trim_text and len(t_text) > len(trim_text) and re.search(
                _BOUND_L + re.escape(trim_text) + _BOUND_R, t_text):
            ti, trim_text, trim_src = t_ti, t_text, "title"
        elif _is_perf(trims[ti]) and not _is_perf(trims[t_ti]):
            # specifics claim a performance model the title contradicts ("Model: S3" + "S line")
            ti, trim_text, trim_src = t_ti, t_text, "title"
    if ti is None and hint_n:
        ti, trim_text = _pick_trim(cm, _trim_matches(cm, hint_n, mrx, mph), gen, year, year_cands)
        trim_src = "hint"

    # engines named in the text
    eng_matches = _engine_matches(cm, sp_text) + eng_title + (_engine_matches(cm, hint_n) if hint_n else [])

    # trim from an engine only one trim has
    if ti is None and eng_matches:
        for m in sorted(eng_matches, key=lambda m: -len(m.text)):
            if not _distinctive_engine_phrase(m.text):
                continue
            slugs = {}
            for ei in m.owners:
                e, egens, etrims = cm.engines[ei]
                for t_i in etrims:
                    if _trim_ok(trims[t_i], gen, year) and _engine_ok(e, egens, gen, year):
                        slugs.setdefault(trims[t_i].slug, t_i)
            owners_all = {cm.engines[ei][2] for ei in m.owners}
            gen_only = any(not o for o in owners_all)
            if len(slugs) == 1 and not gen_only:
                ti = next(iter(slugs.values()))
                trim_text, trim_src = m.text, "engine"
                break

    if ti is None:
        ti, num_text = _number_trim(cm, title_n, mrx, mph, gen, year)
        if ti is not None:
            trim_text, trim_src = num_text, "title"

    trim = trims[ti] if ti is not None else None

    # generation from year, tie-broken by trim / engine
    if gen is None and year_cands:
        cands = list(year_cands)
        if len(cands) > 1 and trim is not None:
            narrowed = [g for g in cands if (not trim.generations or g in trim.generations)]
            same_slug = [t for t in trims if t.slug == trim.slug]
            if any(t.generations for t in same_slug):
                union = {g for t in same_slug for g in t.generations} if all(t.generations for t in same_slug) else None
                if union is not None:
                    narrowed = [g for g in cands if g in union]
            cands = narrowed or cands
        if len(cands) > 1 and eng_matches:
            egens = set()
            for m in eng_matches:
                for ei in m.owners:
                    e, eg, _ = cm.engines[ei]
                    if _engine_ok(e, frozenset(), None, year):
                        if eg:
                            egens |= set(eg)
                        else:
                            egens = None
                            break
                if egens is None:
                    break
            if egens:
                cands = [g for g in cands if g in egens] or cands
        if len(cands) > 1 and eng_matches:
            # a generation whose years span the named engine's whole production run
            ranges = [cm.engines[ei][0].years for m in eng_matches for ei in m.owners if cm.engines[ei][0].years]
            by_slug = {g.slug: g.years for g in gens}
            cover = [g for g in cands if any(by_slug[g][0] <= r0 and r1 <= by_slug[g][1] for r0, r1 in ranges)]
            cands = cover or cands
        if len(cands) == 1:
            gen = cands[0]
            ev["generation"] = f"year {year}"
        else:
            by_slug = {g.slug: g.years for g in gens}
            guess = _boundary_guess(cands, by_slug, year, _late_plate(title_n, year))
            if guess:
                gen = guess
                ev["generation"] = f"year {year} (likeliest of {'/'.join(cands)})"
                cands = [guess] + [g for g in cands if g != guess]
            ident.generation_candidates = tuple(cands)
    elif gen is None and not year and len(gens) == 1:
        gen = gens[0].slug
        ev["generation"] = "only generation"
    elif gen is None and not year and trim is not None:
        tg = {g for t in trims if t.slug == trim.slug for g in t.generations} \
            if all(t.generations for t in trims if t.slug == trim.slug) else set()
        if not tg:
            # the trim's own production years ("S60 R": 2003-2007) fall inside one generation
            spans = [t.years for t in trims if t.slug == trim.slug and t.years]
            tg = {g.slug for g in gens for y0, y1 in spans if g.years[0] < y1 and y0 < g.years[1]} \
                if spans else set()
        if len(tg) == 1:
            gen = next(iter(tg))
            ev["generation"] = "trim " + trim.name
    if gen is None and not year and eng_matches:
        gen = _engine_generation(cm, gens, eng_matches)
        if gen:
            ev["generation"] = "engine " + "/".join(m.text for m in eng_matches)
    if gen is None and not year and len(gens) > 1 and all(g.engines for g in gens):
        cc, cc_text = _text_cc(title_n)
        fuel = _text_fuel(title_n)[0]
        if cc and fuel:
            fit = [g.slug for g in gens if any(e.cc and abs(e.cc - cc) <= 60 and e.fuel == fuel for e in g.engines)]
            if len(fit) == 1:
                gen = fit[0]
                ev["generation"] = f"only generation with a {cc_text} {fuel}"
    ident.generation = gen

    if trim is not None:
        # a same-slug trim object that fits the generation better carries the right engines
        if gen and trim.generations and gen not in trim.generations:
            better = next((t for t in trims if t.slug == trim.slug and (not t.generations or gen in t.generations)), None)
            trim = better or trim
        ident.trim = trim.slug
        ident.trim_tier = trim.tier
        ident.performance = trim.performance
        ident.perf_badge = trim.slug if trim.perf_badge else None
        ev["trim"] = f"{trim_src}: {trim_text}" if trim_src != "title" else trim_text

    _fill_engine(ident, cm, spec, title_n, sp_text, hint_n, eng_matches, trim, gen, year)
    ident.variant, vtext = _variant(ident.make, " ".join(t for t in (sp_text, title_n) if t))
    if ident.variant:
        ev["variant"] = vtext
    _fill_generic(ident, spec, title_n, year, taken, model=model)


_VARIANT_RES = {
    "bmw": re.compile(r"(?<![a-z0-9.])(m?\d{3}) (xe|d|i|e|is|sd|td|li|ld|xd|ci)(?![a-z0-9])"),
    "mercedes-benz": re.compile(
        r"(?<![a-z0-9.])(a|b|c|e|s|g|r|v|x|cl|cla|cls|clk|gl|gla|glb|glc|gle|gls|ml|sl|slc|slk)(\d{3})"
        r"(?: (d|cdi|bluetec|e|h|cgi|k|de|kompressor))?( hybrid)?(?![a-z0-9])"),
    "mercedes-van": re.compile(r"(?<![a-z0-9.])(\d{3}) ?(cdi|d)(?![a-z0-9])"),
    "volvo": re.compile(r"(?<![a-z0-9.])([dt][2-8]|b[45]\d{3}t?)(?![a-z0-9])"),
    "lexus": re.compile(r"(?<![a-z0-9.])(is|gs|rx|nx|ct|ls|rc|ux|es|lc|sc)\s?(\d{3})(?: ?(h|d)(?![a-z0-9]))?(?![a-z0-9])"),
}
_MERC_SUFFIX = {"d": "d", "cdi": "d", "bluetec": "d", "e": "e", "h": "h", "cgi": "", "k": "", "kompressor": "",
                "de": "de"}


def _variant(make: str | None, text: str) -> tuple[str | None, str | None]:
    """The model code a BMW / Mercedes / Volvo / Lexus title shows: '320d', 'c220d', 'd4', 'is250'."""
    rx = _VARIANT_RES.get(make or "")
    m = rx.search(text) if rx and text else None
    if not m and make == "mercedes-benz" and text:
        van = _VARIANT_RES["mercedes-van"].search(text)
        if van:
            return f"{van.group(1)}-cdi", van.group(0)
    if not m:
        return None, None
    if make == "bmw":
        return m.group(1) + m.group(2), m.group(0)
    if make == "mercedes-benz":
        suffix = "h" if m.group(4) else _MERC_SUFFIX.get(m.group(3) or "", "")
        return m.group(1) + m.group(2) + suffix, m.group(0)
    if make == "volvo":
        return m.group(1), m.group(0)
    return m.group(1) + m.group(2) + (m.group(3) or ""), m.group(0)


def _get_norm(idx: _Index, spec: dict, *names: str) -> str:
    v = _get(spec, *names)
    return idx.text(v) if v else ""


def _title_year(title_n: str, taken: list[tuple[int, int]]) -> int | None:
    for m in _YEAR_RE.finditer(title_n):
        if _covered(taken, m.start(1), m.end(1)):
            continue
        y = int(m.group(1))
        if 1980 <= y <= _CURRENT_YEAR_MAX:
            return y
    m = _PLATE_RE.search(title_n)
    if m:
        y = _plate_year(int(m.group(1)))
        if y:
            return y
    # a bare UK plate number: "09 Golf", "Polo GTi 10", "'07"
    for m in _BARE_PLATE_RE.finditer(title_n):
        if _covered(taken, m.start(1), m.end(1)):
            continue
        y = _plate_year(int(m.group(1)))
        if y:
            return y
    return None


def _engine_generation(cm: _ModelIndex, gens, eng_matches) -> str | None:
    """The one generation every named engine belongs to ("Tucson 1.7 CRDi" → TL), else None."""
    common: set[str] | None = None
    for m in eng_matches:
        here: set[str] = set()
        for ei in m.owners:
            e, egens, _ = cm.engines[ei]
            if egens:
                here |= set(egens)
            elif e.years:
                here |= {g.slug for g in gens if g.years[0] <= e.years[1] and e.years[0] <= g.years[1]}
            else:
                return None
        common = here if common is None else common & here
    return next(iter(common)) if common and len(common) == 1 else None


def _late_plate(title_n: str, year: int) -> bool:
    """True when the year came from a September-February plate ("59 reg" → late 2009)."""
    for rx in (_PLATE_RE, _BARE_PLATE_RE):
        for m in rx.finditer(title_n):
            n = int(m.group(1))
            if n >= 51 and _plate_year(n) == year:
                return True
    return False


def _boundary_guess(cands: list[str], years: dict[str, tuple[int, int]], year: int,
                    late: bool) -> str | None:
    """The likeliest of overlapping generations for a year, or None when it stays a toss-up.

    In a changeover year most cars sold are still the outgoing generation (replacements
    usually launch late in the year), so a generation starting that year counts against
    it; after a September plate the outgoing generation's last year counts against it
    instead. Anything else (a year inside both runs) stays a toss-up."""
    def penalty(slug: str) -> int:
        start, end = years[slug]
        if start == year and end == year:
            return 1
        if late:
            return 1 if end == year else 0
        return 1 if start == year else 0
    scored = sorted(cands, key=penalty)
    if penalty(scored[0]) == 0 and all(penalty(c) > 0 for c in scored[1:]):
        return scored[0]
    return None


def _plate_year(n: int) -> int | None:
    """UK registration plate age identifier → year: 09 → 2009 (March), 59 → 2009 (September)."""
    if 2 <= n <= _CURRENT_YEAR_MAX - 2000:
        return 2000 + n
    if 51 <= n <= _CURRENT_YEAR_MAX - 1950:
        return 2000 + n - 50
    return None


def _text_cc(text: str, taken: list[tuple[int, int]] | None = None) -> tuple[int | None, str | None]:
    m = _CC_RE.search(text)
    if m and 500 <= int(m.group(1)) <= 8500:
        return int(m.group(1)), m.group(0)
    for m in _LITRES_RE.finditer(text):
        litres = float(m.group(1))
        if 0.6 <= litres <= 6.8:
            return int(round(litres * 1000)), m.group(0)
    return None, None


def _text_power(text: str) -> tuple[int | None, str | None]:
    m = _PS_RE.search(text)
    if m and 40 <= int(m.group(1)) <= 1600:
        return int(m.group(1)), m.group(0)
    m = _KW_RE.search(text)
    if m and 30 <= int(m.group(1)) <= 900:
        return int(round(int(m.group(1)) * 1.36)), m.group(0)
    return None, None


def _text_fuel(text: str) -> tuple[str | None, str | None, bool]:
    """(fuel, matched text, strong). Strong = a fuel word or engine technology; weak = a
    model-code letter ("320 d")."""
    if not text:
        return None, None, False
    for fuel in ("plugin-hybrid", "hybrid", "electric", "lpg"):
        m = _FUEL_WORDS[fuel].search(text)
        if m:
            return fuel, m.group(0), True
    d = _FUEL_WORDS["diesel"].search(text)
    p = _FUEL_WORDS["petrol"].search(text)
    if d and not p:
        return "diesel", d.group(0), True
    if p and not d:
        return "petrol", p.group(0), True
    if d and p:
        if d.group(0) == "diesel" and p.group(0) != "petrol":
            return "diesel", "diesel", True
        if p.group(0) == "petrol" and d.group(0) != "diesel":
            return "petrol", "petrol", True
        return None, None, False
    lit = _LITRE_FUEL_RE.search(text)
    if lit:
        return ("petrol" if lit.group(1) == "i" else "diesel"), lit.group(0), True
    code = _CODE_FUEL_RE.search(text)
    if code and code.group(1) in _CODE_FUEL:
        return _CODE_FUEL[code.group(1)], code.group(0), False
    return None, None, False


def _fill_engine(ident: VehicleIdentity, cm: _ModelIndex, spec: dict, title_n: str, sp_text: str,
                 hint_n: str, eng_matches: list[_Match], trim: Trim | None, gen: str | None,
                 year: int | None) -> None:
    ev = ident.evidence
    trims = cm.model.trims
    trim_slug = trim.slug if trim else None
    gy = next((g.years for g in cm.model.generations if g.slug == gen), None)

    # specifics
    cc = _spec_cc(_get(spec, "engine size", "engine capacity", "engine cc", "engine displacement",
                       "capacity", "cc"))
    if cc:
        ev["engine_cc"] = "specifics"
    fuel = _spec_fuel(_get(spec, "fuel type", "fuel"))
    if fuel:
        ev["fuel"] = "specifics"
        if fuel == "hybrid" and _FUEL_WORDS["plugin-hybrid"].search(title_n):
            fuel, ev["fuel"] = "plugin-hybrid", "specifics hybrid + title plug-in"
    power = _spec_power(_get(spec, "power", "engine power", "bhp", "horsepower", "power (bhp)",
                             "engine power (bhp)"))
    if power:
        ev["power_ps"] = "specifics"

    # the engine named in the text, restricted to the trim / generation / year
    engine: Engine | None = None
    picked: list[Engine] = []
    for m in sorted(eng_matches, key=lambda m: -len(m.text)):
        fits = []
        for ei in m.owners:
            e, egens, etrims = cm.engines[ei]
            if not _engine_ok(e, egens, gen, year, gy):
                continue
            if trim_slug and etrims and not any(trims[t].slug == trim_slug for t in etrims):
                continue
            fits.append(e)
        if fits:
            picked = fits
            ev["engine"] = m.text
            break
    by_alias = bool(picked)
    if not picked and trim is not None:
        same = [t for t in trims if t.slug == trim.slug and _trim_ok(t, gen, None)] or [trim]
        picked = [e for t in same for e in t.engines if _engine_ok(e, frozenset(t.generations), gen, year, gy)]
        if picked:
            ev.setdefault("engine", "trim " + trim.name)
    from_pool = False
    if not picked and (gen or year):
        # no engine named and none listed for the trim: the generation's ordinary engines,
        # used only once the stated engine size narrows them ("2008 Civic Type S 1.8" → petrol)
        picked = [e for e, egens, etrims in cm.engines
                  if _engine_ok(e, egens, gen, year, gy) and (gen is None or not egens or gen in egens)
                  and not any(_is_perf(trims[t]) for t in etrims)]
        from_pool = bool(picked)

    # text figures
    texts = " ".join(t for t in (sp_text, title_n) if t)
    t_cc, t_cc_text = _text_cc(texts)
    t_power, t_power_text = _text_power(texts)
    t_fuel, t_fuel_text, t_fuel_strong = _text_fuel(texts)

    # narrow picked engines by what the text / specifics say
    def narrow(engs, attr, value, tol=0.0):
        if value is None or not engs:
            return engs
        keep = [e for e in engs if getattr(e, attr) is not None and (
            abs(getattr(e, attr) - value) <= tol * value if tol else getattr(e, attr) == value)]
        return keep or engs

    if from_pool:
        size = cc or t_cc
        narrowed = narrow(picked, "cc", size, 0.06) if size else picked
        picked = narrowed if size and len(narrowed) < len(picked) or (size and len(picked) == 1) else []
    picked = narrow(picked, "cc", cc or t_cc, 0.06)
    picked = narrow(picked, "fuel", fuel or t_fuel)
    picked = narrow(picked, "power_ps", power or t_power, 0.04)
    if len(picked) == 1:
        engine = picked[0]

    def unanimous(attr):
        vals = {getattr(e, attr) for e in picked}
        return vals.pop() if len(vals) == 1 else None

    label = "engine " + (engine.label if engine else picked[0].label) if picked else ""
    if cc is None:
        exact = unanimous("cc")
        if t_cc and exact and not from_pool and t_cc_text and "cc" not in t_cc_text and \
                abs(exact - t_cc) <= 0.06 * t_cc:
            cc, ev["engine_cc"] = exact, f"{t_cc_text} ({label})"
        elif t_cc:
            cc, ev["engine_cc"] = t_cc, t_cc_text
        elif unanimous("cc"):
            cc, ev["engine_cc"] = unanimous("cc"), label
    if fuel is None:
        if t_fuel and t_fuel_strong:
            fuel, ev["fuel"] = t_fuel, t_fuel_text
        elif by_alias and unanimous("fuel"):
            fuel, ev["fuel"] = unanimous("fuel"), label
        elif t_fuel:
            fuel, ev["fuel"] = t_fuel, t_fuel_text
        elif unanimous("fuel"):
            fuel, ev["fuel"] = unanimous("fuel"), label
    if power is None:
        if t_power:
            power, ev["power_ps"] = t_power, t_power_text
        elif unanimous("power_ps") and (len(picked) == 1 or unanimous("cc")):
            power, ev["power_ps"] = unanimous("power_ps"), label
    if fuel is None and ident.trim and ev.get("trim"):
        # the grade names the fuel: "Cooper D", "One D", "Cooper SD", "TDI SE"
        last = str(ev["trim"]).split(" ")[-1]
        if last in ("d", "sd", "td", "tds", "diesel") or last.endswith("tdi"):
            fuel, ev["fuel"] = "diesel", "trim " + str(ev["trim"])
    if fuel is None and cm.engines and all(e.fuel == "electric" for e, _, _ in cm.engines):
        fuel, ev["fuel"] = "electric", "model is electric only"
    if fuel is None and hint_n:
        fuel, txt, _ = _text_fuel(hint_n)
        if fuel:
            ev["fuel"] = "hint: " + txt
    ident.engine_cc = cc
    ident.fuel = fuel
    ident.power_ps = power


def _fill_generic(ident: VehicleIdentity, spec: dict, title_n: str, year: int | None,
                  taken: list[tuple[int, int]], model: Model | None = None) -> None:
    """Transmission, drivetrain, body, and (without a model) year / cc / fuel."""
    ev = ident.evidence
    if ident.model is None:
        y = _spec_year(_get(spec, "year", "registration year", "year of manufacture", "model year"))
        if y:
            ev["year"] = "specifics"
        else:
            y = _title_year(title_n, taken)
            if y:
                ev["year"] = "title"
            elif year:
                y = int(year) if 1980 <= int(year) <= _CURRENT_YEAR_MAX else None
                if y:
                    ev["year"] = "hint"
        ident.year = y
        cc = _spec_cc(_get(spec, "engine size", "engine capacity", "engine cc"))
        if cc:
            ev["engine_cc"] = "specifics"
        else:
            cc, txt = _text_cc(title_n)
            if cc:
                ev["engine_cc"] = txt
        ident.engine_cc = cc
        fuel = _spec_fuel(_get(spec, "fuel type", "fuel"))
        if fuel:
            ev["fuel"] = "specifics"
        else:
            fuel, txt, _ = _text_fuel(title_n)
            if fuel:
                ev["fuel"] = txt
        ident.fuel = fuel
        p = _spec_power(_get(spec, "power", "engine power"))
        if p:
            ev["power_ps"] = "specifics"
        else:
            p, txt = _text_power(title_n)
            if p:
                ev["power_ps"] = txt
        ident.power_ps = p

    trans = _spec_transmission(_get(spec, "transmission", "gearbox"))
    if trans:
        ev["transmission"] = "specifics"
    else:
        m = _TRANS_AUTO_RE.search(title_n)
        if m:
            trans, ev["transmission"] = "automatic", m.group(0)
        else:
            m = _TRANS_MANUAL_RE.search(title_n)
            if m:
                trans, ev["transmission"] = "manual", m.group(0)
    ident.transmission = trans

    drive = _spec_drive(_get(spec, "drive type", "drivetrain", "drive train", "drive"))
    if drive:
        ev["drivetrain"] = "specifics"
    else:
        for name, rx in _DRIVE_RES.items():
            m = rx.search(title_n)
            if m:
                drive, ev["drivetrain"] = name, m.group(0)
                break
    ident.drivetrain = drive

    body = _spec_body(_get(spec, "body type", "body style", "bodystyle", "body"))
    if body:
        ev["body_type"] = "specifics"
    else:
        for name, rx in _BODY_RES:
            if name == "hatchback" and model is not None and model.body_types and \
                    "hatchback" not in model.body_types:
                continue
            m = rx.search(title_n)
            if m:
                body, ev["body_type"] = name, m.group(0)
                break
        if body is None and model is not None and len(model.body_types) == 1:
            body, ev["body_type"] = model.body_types[0], "model"
    ident.body_type = body
