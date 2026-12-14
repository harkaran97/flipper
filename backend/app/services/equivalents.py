"""
equivalents.py

What a car IS, for valuation (TASK_042 W1, rebuilt on services/vehicle_identity).

Every car — the subject and each comparable — is decoded into a VehicleIdentity
(make → model → generation → trim → engine) by vehicle_identity.decode, and two cars
are comparable only when vehicle_identity.compare says so: a Golf R is not a GTI is
not a GTD is not a GT is not an R-Line. This module keeps the small Spec API the
valuation code and the app use, derived from that identity:

- spec_of(specifics, title, make_hint, model_hint, year_hint) -> Spec (identity inside)
- spec_of_vehicle(vehicle, title)  -> Spec   (Vehicle fields as specifics + listing title)
- spec_identity(spec)              -> VehicleIdentity
- comparable_specifics(…)          -> stored spec columns as decode() specifics
- equivalent_key(spec)             -> "v3|" + identity_key + "|" + year
- display_names(identity)          -> ("Mk6", "GT")
- spec_line(…)                     -> "Mk6 · GT · 2.0 diesel · manual · 2010 · 78,000 miles"

Spec.performance is True for hot / super cars (GTI, ST, M135i, Golf R, RS3…);
Spec.perf_badge names the distinct performance model. Spec.variant is a display-only
model code (120d, C220d, TDI, GTI…) and is never used for matching.
"""
import re
from dataclasses import dataclass, field, fields
from functools import lru_cache

from app.services.vehicle_identity import VehicleIdentity, decode, identity_key
from app.services.vehicle_identity.catalogue import all_makes

KEY_VERSION = "v3"
_PERF_CLASSES = ("hot", "super")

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
# BMW X / Z codes: only the model code when written "xDrive30d"
_BMW_XDRIVE_RE = re.compile(r"\b[xs]drive\s?(\d{2})(d|i|e)\b", re.IGNORECASE)
# Mercedes model codes: C220, C 220 d, E350 CDI, A180, CLA200, GLC 250d
_MERC_CODE_RE = re.compile(
    r"\b(a|b|c|e|s|cla|cls|gla|glb|glc|gle|gls|ml|sl|slk|clk|v)\s?(\d{3})\s?(d|cdi|bluetec|e|h)?\b",
    re.IGNORECASE,
)


@dataclass
class Spec:
    """The facts that set a car's price (beyond age and mileage), from its VehicleIdentity."""
    make: str | None = None              # catalogue make slug: "volkswagen"
    model: str | None = None             # catalogue model slug: "golf", "1-series"
    variant: str | None = None           # display-only model code: "120d", "TDI", "GTI"
    engine_cc: int | None = None
    fuel: str | None = None
    transmission: str | None = None
    year: int | None = None
    performance: bool = False            # a hot / super car
    generation: str | None = None        # generation slug: "mk6" (None when unknown / ambiguous)
    trim: str | None = None              # trim slug: "gt", "gti", "m-sport"
    perf_badge: str | None = None        # trim slug of a distinct performance model
    identity: VehicleIdentity | None = field(default=None, repr=False, compare=False)

    def as_dict(self) -> dict:
        return {f.name: getattr(self, f.name) for f in fields(self) if f.name != "identity"}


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


def _display_code(raw: str) -> str:
    """'m135i' → 'M135i', 'c63' → 'C63', '330e' → '330e'."""
    s = re.sub(r"\s+", "", raw)
    return s[:-1].upper() + s[-1].lower() if s[-1:].lower() in ("i", "d", "e") and len(s) > 2 else s.upper()


def variant_of(make: str | None, text: str, perf_badge_name: str | None = None) -> str | None:
    """
    Display-only model code from model + trim + title: BMW / Mercedes codes first, then
    the performance trim's name (decoded by vehicle_identity), then engine technology
    codes. None when nothing recognisable. Never used for matching.
    """
    if not text:
        return perf_badge_name
    mk = normalise_make(make)
    if mk == "bmw":
        m = _BMW_CODE_RE.search(text)
        if m:
            return _display_code(m.group(1) + m.group(2))
        m = _BMW_XDRIVE_RE.search(text)
        if m:
            return f"{m.group(1)}{m.group(2).lower()}"
    if mk == "mercedes-benz":
        m = _MERC_CODE_RE.search(text)
        if m:
            suffix = m.group(3) or ""
            suffix = "d" if suffix.lower() in ("d", "cdi", "bluetec") else suffix.lower()
            return f"{m.group(1).upper()}{m.group(2)}{suffix}"
    if perf_badge_name:
        return perf_badge_name
    codes = [m.group(1).lower() for m in _TECH_RE.finditer(text)]
    if codes:
        code = next((c for c in codes if c in _PRIORITY_TECH), codes[0])
        return _TECH_CODES[code]
    return None


@lru_cache(maxsize=1)
def _catalogue_names() -> tuple[dict, dict]:
    gens: dict[tuple[str, str, str], str] = {}
    trims: dict[tuple[str, str, str], str] = {}
    for make in all_makes():
        for model in make.models:
            for g in model.generations:
                gens.setdefault((make.slug, model.slug, g.slug), g.name)
            for t in model.trims:
                trims.setdefault((make.slug, model.slug, t.slug), t.name)
    return gens, trims


def catalogue_names(ident: VehicleIdentity | None) -> tuple[str | None, str | None]:
    """
    (make, model) catalogue display names of an identity: ("Renault", "Clio"). Used for
    marketplace searches, where the AI-filled Vehicle.model ("CLIO TECHNO 1.6 HYBRID")
    is not a value eBay's Model aspect knows. None for parts the decoder didn't find.
    """
    if ident is None or not ident.make:
        return None, None
    for make in all_makes():
        if make.slug != ident.make:
            continue
        model_name = next((m.name for m in make.models if m.slug == ident.model), None)
        return make.name, model_name
    return None, None


def display_names(ident: VehicleIdentity | None) -> tuple[str | None, str | None]:
    """
    (generation, trim) display names of an identity: ("Mk6", "GT"). An ambiguous
    generation reads "Mk5/Mk6"; unknown parts are None.
    """
    if ident is None or not ident.make or not ident.model:
        return None, None
    gens, trims = _catalogue_names()
    mm = (ident.make, ident.model)
    if len(ident.generation_candidates) > 1:
        # A guessed generation (changeover year) is still ambiguous: show every candidate
        gen = "/".join(gens.get((*mm, g), g) for g in ident.generation_candidates)
    elif ident.generation:
        gen = gens.get((*mm, ident.generation), ident.generation)
    else:
        gen = None
    trim = trims.get((*mm, ident.trim), ident.trim) if ident.trim else None
    return gen, trim


def spec_from_identity(ident: VehicleIdentity, text: str = "") -> Spec:
    """A Spec carrying `ident`; `text` (model + trim + title) gives the display variant."""
    _gen, trim_name = display_names(ident)
    return Spec(
        make=ident.make, model=ident.model,
        variant=variant_of(ident.make, text, trim_name if ident.perf_badge else None),
        engine_cc=ident.engine_cc, fuel=ident.fuel, transmission=ident.transmission, year=ident.year,
        performance=ident.performance in _PERF_CLASSES, generation=ident.generation, trim=ident.trim,
        perf_badge=ident.perf_badge, identity=ident,
    )


def spec_identity(spec: Spec) -> VehicleIdentity:
    """The spec's decoded identity, or one rebuilt from its fields (a Spec made by hand)."""
    if spec.identity is not None:
        return spec.identity
    return VehicleIdentity(
        make=spec.make, model=spec.model, generation=spec.generation, trim=spec.trim,
        performance=("hot" if spec.performance else None), perf_badge=spec.perf_badge,
        engine_cc=spec.engine_cc, fuel=spec.fuel, transmission=spec.transmission, year=spec.year,
    )


def spec_of(specifics: dict | list | None, title: str = "", make_hint: str | None = None,
            model_hint: str | None = None, year_hint: int | None = None) -> Spec:
    """
    Spec of one car: vehicle_identity.decode(title, specifics, hints). `specifics` are eBay
    item specifics (a localizedAspects list or a {name: value} dict with names such as
    'Engine Size', 'Fuel Type') or Vehicle fields (engine_cc, fuel_type, trim…).
    """
    ident = decode(title or "", specifics, make_hint=make_hint, model_hint=model_hint, year_hint=year_hint)
    spec_d = specifics if isinstance(specifics, dict) else {}
    text = " ".join(str(v) for v in (spec_d.get("model"), spec_d.get("trim"), title) if v)
    return spec_from_identity(ident, text)


def spec_of_vehicle(vehicle, title: str = "") -> Spec:
    """Spec of a Vehicle row (AI-filled fields as specifics and hints) plus its listing title."""
    return spec_of({
        "make": vehicle.make, "model": vehicle.model, "year": vehicle.year or None,
        "engine_cc": vehicle.engine_cc, "fuel_type": vehicle.fuel_type,
        "transmission": vehicle.transmission, "trim": vehicle.trim,
    }, title, make_hint=vehicle.make, model_hint=vehicle.model, year_hint=vehicle.year or None)


def comparable_specifics(year=None, engine_cc=None, fuel=None, transmission=None, **extra) -> dict:
    """
    Stored spec columns (comparable_listings, snapshots, sold observations, eBay item
    details) as decode() specifics. Never the stored variant / performance flags.
    """
    out = {"year": year, "engine size": engine_cc, "fuel type": fuel, "transmission": transmission}
    out.update(extra)
    return {k: v for k, v in out.items() if v not in (None, "")}


def engine_litres(engine_cc: int | None) -> str | None:
    """1995 → '2.0', 1598 → '1.6'."""
    if not engine_cc:
        return None
    return f"{round(engine_cc / 1000, 1):.1f}"


def equivalent_key(spec: Spec) -> str:
    """
    The valuation_index key: "v3|" + vehicle_identity.identity_key + "|" + year, e.g.
    'v3|volkswagen|golf|mk6|w3-gt|2.0|diesel|manual|2010'. The "v3" prefix retires every
    row built by the old title parser. The year stays in the key because match tiers
    depend on it (year gap, year-derived generation candidates).
    """
    return f"{KEY_VERSION}|{identity_key(spec_identity(spec))}|{spec.year or '?'}"


def spec_line(variant: str | None, engine_cc: int | None, fuel: str | None, transmission: str | None,
              year: int | None, mileage: int | None, generation: str | None = None,
              trim: str | None = None) -> str:
    """
    'Mk6 · GT · 2.0 diesel · manual · 2010 · 78,000 miles' — unknown parts left out. With
    a trim, the variant is shown only when it is a model code the trim doesn't say ('120d').
    """
    engine = " ".join(p for p in (engine_litres(engine_cc), fuel) if p)
    show_variant = variant if variant and (
        not trim or (any(ch.isdigit() for ch in variant) and variant.lower() != trim.lower())) else None
    parts = [generation, trim, show_variant, engine, transmission, str(year) if year else None,
             f"{mileage:,} miles" if mileage else None]
    return " · ".join(p for p in parts if p)
