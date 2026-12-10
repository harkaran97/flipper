"""
equivalents.py

The spec that sets a car's price (TASK_042 W1). Two cars are EQUIVALENT when they
share make · model · variant · engine size (0.1 L) · fuel · transmission · year.

Pure functions only:
- spec_of(specifics, title, make_hint)  -> Spec   (eBay item specifics or Vehicle fields + title)
- equivalent_key(spec)                  -> str    (the valuation_index key)
- spec_mismatch(subject, comp, ...)     -> bool   (matching rules for a comparable)
- performance_marker(make, text)        -> str | None

The variant is a model code (120d, 320d, C220d, TDI, EcoBoost, GTI…). Performance
versions (BMW M cars, Audi S/RS, AMG, Ford ST/RS, VW GTI/R, Type R, VXR, Cupra,
Renault RS, Peugeot GTi, Mini JCW / Cooper S…) carry a separate flag, and a
comparable's flag must match the subject's. Trim names that only borrow the badge
("M Sport", "S line", "ST-Line", "R-Line", "AMG Line", "AMG Sport", "RS Line", "N Line",
"GT Line") are NOT performance cars.
"""
import re
from dataclasses import asdict, dataclass

ENGINE_TOLERANCE = 0.10

_MAKE_CANON = {
    "vw": "volkswagen", "volkswagen": "volkswagen", "merc": "mercedes-benz",
    "mercedes": "mercedes-benz", "mercedes benz": "mercedes-benz", "mercedes-benz": "mercedes-benz",
    "mini": "mini", "bmw mini": "mini", "citroën": "citroen", "škoda": "skoda",
}

# Engine technology codes → display form. Matched whole-word, case-insensitive.
_TECH_CODES = {
    "tdi": "TDI", "tsi": "TSI", "tfsi": "TFSI", "fsi": "FSI", "gtd": "GTD", "ecoboost": "EcoBoost",
    "ecoblue": "EcoBlue", "tdci": "TDCi", "hdi": "HDi", "bluehdi": "BlueHDi", "e-hdi": "HDi",
    "puretech": "PureTech", "dci": "dCi", "tce": "TCe", "cdti": "CDTi", "cdi": "CDI", "crdi": "CRDi",
    "d-4d": "D-4D", "d4d": "D-4D", "vvt-i": "VVT-i", "vtec": "VTEC", "i-vtec": "i-VTEC",
    "i-dtec": "i-DTEC", "skyactiv-g": "Skyactiv-G", "skyactiv-d": "Skyactiv-D", "jtd": "JTD",
    "multijet": "MultiJet", "multiair": "MultiAir", "t-jet": "T-Jet", "ecotec": "Ecotec",
    "turbo d": "Turbo D", "sdv6": "SDV6", "td4": "TD4", "sd4": "SD4", "ed4": "eD4", "si4": "Si4",
    "td6": "TD6", "tdv6": "TDV6", "d150": "D150", "d180": "D180", "d240": "D240",
}
_TECH_RE = re.compile(
    r"(?<![\w-])(" + "|".join(re.escape(k) for k in sorted(_TECH_CODES, key=len, reverse=True)) + r")(?![\w-])",
    re.IGNORECASE,
)
# Codes that name the version more precisely than other codes in the same title win
# whatever the word order: "Golf 2.0 TDI GTD" is a GTD, "1.6 HDi BlueHDi" a BlueHDi.
_PRIORITY_TECH = ("gtd", "bluehdi", "e-hdi")

# BMW model codes: 116d, 120d, 320i, 330e, 520d, 335is, M135i … (suffix letter required)
_BMW_CODE_RE = re.compile(r"\b(m?[1-8]\d{2})\s?(d|i|e|is|sd|ci|td|tds)\b", re.IGNORECASE)
# BMW X / Z codes: X5 xDrive30d → "30d" is too loose, so only the model code when written "xDrive30d"
_BMW_XDRIVE_RE = re.compile(r"\b[xs]drive\s?(\d{2})(d|i|e)\b", re.IGNORECASE)
# Mercedes model codes: C220, C 220 d, E350 CDI, A180, CLA200, GLC 250d
_MERC_CODE_RE = re.compile(
    r"\b(a|b|c|e|s|cla|cls|gla|glb|glc|gle|gls|ml|sl|slk|clk|v)\s?(\d{3})\s?(d|cdi|bluetec|e|h)?\b",
    re.IGNORECASE,
)

# Performance markers by make. Each pattern is matched on lowercased model + trim + title.
# Trims that borrow the badge are excluded by negative lookaheads.
_NOT_LINE = r"(?![- ]?line\b)"
_PERFORMANCE: dict[str, list[tuple[str, str | None]]] = {
    "bmw": [
        (r"\b1\s?m\b(?![- ]?sport)", "1M"),
        (r"\bm\d{3}[id]\b", None),                    # M135i, M140i, M240i, M340i, M550d
        (r"\b[xs]drive\s?m\d{2}[id]\b|\bm50[id]\b", None),
        (r"\bm[2-8]\b(?![- ]?sport)", None),          # M2…M8, never "M Sport"
        (r"\b[xz][3-7]\s?m\b(?![- ]?(sport|performance))(?!\d)", None),
    ],
    "audi": [
        (r"\brs\s?q?[1-8]\b", None),                  # RS3, RS 4, RSQ3, RS6
        (r"\bsq[2578]\b", None),
        (r"\bs[1-8]\b", None),                        # S1…S8 (S line has no digit)
        (r"\btts\b|\btt\s?rs\b|\br8\b", None),
    ],
    "mercedes-benz": [
        (r"\b(a|c|e|s|cla|cls|gla|glc|gle|g|sl|slk|ml|cl|clk)\s?(35|43|45|55|63|65)\b", None),
        (r"\bamg\b(?![- ]?(line|sport)\b)", "AMG"),   # "AMG Line" / "AMG Sport" are trims
    ],
    "ford": [
        (r"\bst(?:-?[123])?\b" + _NOT_LINE, "ST"),
        (r"\brs\b" + _NOT_LINE, "RS"),
        (r"\bxr[234]i?\b", None),
    ],
    "volkswagen": [
        (r"\bgti\b", "GTI"),
        (r"\b(golf|polo|scirocco|tiguan|t-roc|arteon|passat|touareg)\s+r\b" + _NOT_LINE, "R"),
        (r"\br3[26]\b", None),
    ],
    "honda": [(r"\btype[- ]?r\b", "Type R")],
    "vauxhall": [(r"\bvxr\b" + _NOT_LINE, "VXR"), (r"\bopc\b", "OPC")],
    "seat": [(r"\bcupra\b(?!\s?(born|formentor|ateca|leon e-hybrid))", "Cupra")],
    "renault": [
        (r"\b(rs|r\.s\.?)(?=\s|$|\d)" + _NOT_LINE, "RS"),
        (r"\brenault\s?sport\b|\brenaultsport\b", "RS"),
        (r"\btrophy\b", "Trophy"),
    ],
    "peugeot": [(r"\bgti\b", "GTi"), (r"\brcz\s?r\b", "RCZ R")],
    "mini": [
        (r"\bjcw\b|\bjohn\s+cooper\s+works\b", "JCW"),
        (r"\bcooper\s?s\b(?![- ]?(e|d)\b)", "Cooper S"),
    ],
    "hyundai": [(r"\bi[23]0\s?n\b" + _NOT_LINE, None)],
    "toyota": [(r"\bgr\s?yaris\b|\bgr86\b|\bgr\s?supra\b", None)],
    "skoda": [(r"\bv\s?rs\b", "vRS")],
    "nissan": [(r"\bnismo\b", "Nismo"), (r"\bgt-?r\b", "GT-R")],
    "subaru": [(r"\bwrx\b|\bsti\b", None)],
    "mitsubishi": [(r"\bevo(lution)?\b", "Evo")],
}
_PERFORMANCE_RE = {
    make: [(re.compile(p, re.IGNORECASE), label) for p, label in pats] for make, pats in _PERFORMANCE.items()
}

# Engine size in a title: "1.6 TDI", "2.0L", "1.0 EcoBoost", "1998cc", "1,995 cc".
# "Mk3.5" / "Mk 7.5" are generations, not litres.
_LITRES_RE = re.compile(r"(?<![\d.£$])(?<!mk)(?<!mk )([0-7]\.\d)\s?(?:l\b|litre|liter|ltr)?(?![\d.])",
                        re.IGNORECASE)
_LITRES_MIN, _LITRES_MAX = 0.6, 6.5
_CC_RE = re.compile(r"\b(\d{3,4})\s?cc\b", re.IGNORECASE)
_THOUSANDS_RE = re.compile(r"(?<=\d),(?=\d{3}(?!\d))")


@dataclass
class Spec:
    """The facts that set a car's price (beyond age and mileage)."""
    make: str | None = None
    model: str | None = None
    variant: str | None = None
    engine_cc: int | None = None
    fuel: str | None = None
    transmission: str | None = None
    year: int | None = None
    performance: bool = False

    def as_dict(self) -> dict:
        return asdict(self)


def normalise_make(make: str | None) -> str | None:
    if not make or make.strip().lower() in ("unknown", "none", ""):
        return None
    m = make.strip().lower()
    return _MAKE_CANON.get(m, m)


def make_aliases(make: str | None) -> set[str]:
    """Lowercase spellings that normalise to the same make: 'volkswagen' → {'volkswagen', 'vw'}."""
    canon = normalise_make(make)
    if not canon:
        return set()
    return {canon} | {k for k, v in _MAKE_CANON.items() if v == canon}


def normalise_model(make: str | None, model: str | None) -> str | None:
    """Lowercase, make prefix removed; BMW '320d' → '3 series', Mercedes 'C220' → 'c-class'."""
    if not model or model.strip().lower() in ("unknown", "none", ""):
        return None
    m = re.sub(r"\s+", " ", model.strip().lower())
    mk = normalise_make(make) or ""
    for prefix in {mk, mk.replace("-benz", ""), "vw", "mercedes"}:
        if prefix and m.startswith(prefix + " "):
            m = m[len(prefix) + 1:]
    if mk == "bmw":
        code = re.match(r"^m?([1-8])\d{2}\s?[a-z]{0,3}$", m)
        if code:
            return f"{code.group(1)} series"
        series = re.match(r"^([1-8])[- ]?series\b", m)
        if series:
            return f"{series.group(1)} series"
    if mk == "mercedes-benz":
        code = re.match(r"^([abces])\s?\d{3}\b", m)
        if code:
            return f"{code.group(1)}-class"
        cls = re.match(r"^([abces])[- ]class\b", m)
        if cls:
            return f"{cls.group(1)}-class"
    return m


def normalise_fuel(fuel: str | None) -> str | None:
    if not fuel:
        return None
    f = fuel.lower()
    if "hybrid" in f or "phev" in f:
        return "hybrid"
    if "electric" in f or f.strip() in ("ev", "bev"):
        return "electric"
    if "diesel" in f:
        return "diesel"
    if "petrol" in f or "gasoline" in f or "unleaded" in f:
        return "petrol"
    if "lpg" in f or "gas" in f:
        return "lpg"
    return None


def normalise_transmission(t: str | None) -> str | None:
    if not t:
        return None
    s = t.lower()
    if "manual" in s:
        return "manual"
    if any(k in s for k in ("auto", "dsg", "cvt", "tiptronic", "steptronic", "s tronic", "s-tronic",
                            "powershift", "dct", "pdk", "edc")):
        return "automatic"
    return None


def performance_marker(make: str | None, text: str) -> str | None:
    """
    The performance badge in `text` for this make (e.g. 'M135i', 'GTI', 'RS3'), else None.
    Make unknown → no marker (a bare 'S3' or 'ST' means nothing without the make).
    """
    mk = normalise_make(make)
    if not mk or not text:
        return None
    return _performance_raw(mk, text)


def _display_perf(raw: str) -> str:
    """'m135i' → 'M135i', 'rs3' → 'RS3', 'c63' → 'C63', '330e' → '330e'."""
    s = re.sub(r"\s+", "", raw)
    return s[:-1].upper() + s[-1].lower() if s[-1:].lower() in ("i", "d", "e") and len(s) > 2 else s.upper()


def variant_of(make: str | None, text: str) -> str | None:
    """
    Model code from model + trim + title: BMW/Mercedes codes first, then performance
    badges, then engine technology codes. None when nothing recognisable.
    """
    if not text:
        return None
    mk = normalise_make(make)
    if mk == "bmw":
        m = _BMW_CODE_RE.search(text)
        if m:
            return _display_perf(m.group(1) + m.group(2))
        m = _BMW_XDRIVE_RE.search(text)
        if m:
            return f"{m.group(1)}{m.group(2).lower()}"
    if mk == "mercedes-benz":
        m = _MERC_CODE_RE.search(text)
        if m:
            suffix = m.group(3) or ""
            suffix = "d" if suffix.lower() in ("d", "cdi", "bluetec") else suffix.lower()
            return f"{m.group(1).upper()}{m.group(2)}{suffix}"
    perf = _performance_raw(mk, text)
    if perf:
        return perf
    codes = [m.group(1).lower() for m in _TECH_RE.finditer(text)]
    if codes:
        code = next((c for c in codes if c in _PRIORITY_TECH), codes[0])
        return _TECH_CODES[code]
    return None


def _performance_raw(mk: str | None, text: str) -> str | None:
    for rx, label in _PERFORMANCE_RE.get(mk or "", []):
        m = rx.search(text)
        if m:
            return label or _display_perf(m.group(0))
    return None


def engine_cc_from_text(text: str) -> int | None:
    """
    '1.6 TDI' → 1600, '1998cc' / '1,998 cc' → 1998; None when absent or implausible.
    The first plausible litre figure wins ('Golf 7.5 1.6 TDI' → 1600).
    """
    if not text:
        return None
    m = _CC_RE.search(_THOUSANDS_RE.sub("", text))
    if m and 600 <= int(m.group(1)) <= 7000:
        return int(m.group(1))
    for m in _LITRES_RE.finditer(text):
        litres = float(m.group(1))
        if _LITRES_MIN <= litres <= _LITRES_MAX:
            return int(round(litres * 1000))
    return None


def _year(value) -> int | None:
    if value is None:
        return None
    m = re.search(r"(19[89]\d|20\d{2})", str(value))
    return int(m.group(1)) if m else None


def _engine_cc(value) -> int | None:
    if value is None or value == "":
        return None
    if isinstance(value, (int, float)):
        return int(value) if 600 <= value <= 7000 else None
    return engine_cc_from_text(str(value)) or (
        int(value) if str(value).isdigit() and 600 <= int(value) <= 7000 else None
    )


def spec_of(specifics: dict | list | None, title: str = "", make_hint: str | None = None) -> Spec:
    """
    Spec from eBay item specifics (a localizedAspects list or a {name: value} dict with
    eBay names such as 'Engine Size', 'Fuel Type') or Vehicle fields (engine_cc, fuel_type,
    trim…), plus the title for the variant and anything the specifics lack.
    `make_hint` is used when the specifics carry no make (e.g. a LinkUp snippet).
    """
    if isinstance(specifics, list):
        specifics = {a.get("name", ""): a.get("value", "") for a in specifics if isinstance(a, dict)}
    norm = {str(k).strip().lower().replace("_", " "): v for k, v in (specifics or {}).items()
            if v not in (None, "")}

    def get(*names):
        for n in names:
            if n in norm:
                return norm[n]
        return None

    make = normalise_make(get("make")) or normalise_make(make_hint)
    raw_model = get("model")
    title = title or ""
    text = " ".join(str(p) for p in (raw_model, get("trim", "variant", "model variant"), title) if p)

    engine_cc = _engine_cc(get("engine cc", "engine size", "engine capacity")) or engine_cc_from_text(text)
    fuel = normalise_fuel(get("fuel type", "fuel")) or normalise_fuel(_fuel_word(text))
    transmission = normalise_transmission(get("transmission", "gearbox")) or normalise_transmission(
        _transmission_word(text))
    year = _year(get("year", "registration year")) or _year_from_title(title)
    marker = _performance_raw(make, text)
    variant = variant_of(make, text)
    if not fuel and make in ("bmw", "mercedes-benz") and variant:
        # BMW / Mercedes codes carry the fuel: 120d diesel, 118i petrol, 330e hybrid
        fuel = {"d": "diesel", "i": "petrol", "e": "hybrid"}.get(variant[-1:].lower()) \
            if re.search(r"\d[die]$", variant, re.IGNORECASE) else None
    return Spec(
        make=make,
        model=normalise_model(make, raw_model if isinstance(raw_model, str) else None),
        variant=variant,
        engine_cc=engine_cc,
        fuel=fuel,
        transmission=transmission,
        year=year,
        performance=marker is not None,
    )


def spec_of_vehicle(vehicle, title: str = "") -> Spec:
    """Spec of a Vehicle row (AI-filled fields) plus its listing title."""
    return spec_of({
        "make": vehicle.make, "model": vehicle.model, "year": vehicle.year or None,
        "engine_cc": vehicle.engine_cc, "fuel_type": vehicle.fuel_type,
        "transmission": vehicle.transmission, "trim": vehicle.trim,
    }, title)


_FUEL_WORD_RE = re.compile(r"\b(diesel|petrol|hybrid|electric|phev|lpg)\b", re.IGNORECASE)
_TRANS_WORD_RE = re.compile(r"\b(manual|automatic|auto|dsg|cvt|tiptronic|steptronic|s[- ]tronic)\b",
                            re.IGNORECASE)
_TITLE_YEAR_RE = re.compile(r"\b(19[89]\d|20\d{2})\b")


def _fuel_word(text: str) -> str | None:
    words = {m.lower() for m in _FUEL_WORD_RE.findall(text or "")}
    if not words:
        tech = _TECH_RE.search(text or "")
        if tech and tech.group(1).lower() in _DIESEL_TECH:
            return "diesel"
        return None
    if words & {"hybrid", "phev"}:
        return "hybrid"
    return words.pop() if len(words) == 1 else None


_DIESEL_TECH = {"tdi", "gtd", "tdci", "hdi", "bluehdi", "e-hdi", "dci", "cdti", "cdi", "crdi", "d-4d",
                "d4d", "i-dtec", "skyactiv-d", "jtd", "multijet", "ecoblue", "td4", "sd4", "ed4",
                "sdv6", "td6", "tdv6", "turbo d"}


def _transmission_word(text: str) -> str | None:
    m = _TRANS_WORD_RE.search(text or "")
    return m.group(1) if m else None


def _year_from_title(title: str) -> int | None:
    m = _TITLE_YEAR_RE.search(title or "")
    return int(m.group(1)) if m else None


def engine_litres(engine_cc: int | None) -> str | None:
    """1995 → '2.0', 1598 → '1.6'."""
    if not engine_cc:
        return None
    return f"{round(engine_cc / 1000, 1):.1f}"


def equivalent_key(spec: Spec) -> str:
    """
    make|model|variant|litres|fuel|transmission|year|perf-or-std — unknown parts are '?'.
    e.g. 'bmw|1 series|120d|2.0|diesel|manual|2012|std'. A performance car and a standard
    car never share a key (and so never share a valuation_index row).
    """
    parts = [
        spec.make, spec.model, (spec.variant or "").lower() or None, engine_litres(spec.engine_cc),
        spec.fuel, spec.transmission, str(spec.year) if spec.year else None,
        "perf" if spec.performance else "std",
    ]
    return "|".join(p if p else "?" for p in parts)


def spec_mismatch(subject: Spec | None, comp: Spec, engine_tolerance: float = ENGINE_TOLERANCE) -> bool:
    """
    True when `comp` is a different engine or version of car from `subject`:
    fuel differs (both known); engine size outside ±tolerance (both known);
    performance flag differs; variant code differs (both known).
    """
    if subject is None:
        return False
    if subject.fuel and comp.fuel and subject.fuel != comp.fuel:
        return True
    if subject.engine_cc and comp.engine_cc and \
            abs(comp.engine_cc - subject.engine_cc) > engine_tolerance * subject.engine_cc:
        return True
    if bool(subject.performance) != bool(comp.performance):
        return True
    if subject.variant and comp.variant and subject.variant.lower() != comp.variant.lower():
        return True
    return False


def spec_line(variant: str | None, engine_cc: int | None, fuel: str | None, transmission: str | None,
              year: int | None, mileage: int | None) -> str:
    """'120d · 2.0 diesel · manual · 2012 · 78,000 miles' — unknown parts left out."""
    engine = " ".join(p for p in (engine_litres(engine_cc), fuel) if p)
    parts = [variant, engine, transmission, str(year) if year else None,
             f"{mileage:,} miles" if mileage else None]
    return " · ".join(p for p in parts if p)
