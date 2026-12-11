"""
comparables.py

Turns raw comparable listings (eBay Browse results, LinkUp search results) into
one honest market value. Every computation lives here, as pure functions: the
external APIs only supply raw listings.

Pipeline:  raw results → Comparable → clean_for_index() → (valuation_index snapshot)
           → value_from_snapshot(): widening step + nearest-mileage pick → combine_valuation()

TASK_042 W1: every comparable carries a spec (variant, engine, fuel, transmission,
performance flag — services/equivalents.py) and must match the subject's spec;
when fewer than MIN_MATCHED match, the rules widen: exact → year ±2 → engine ±20%
(→ the model's age/mileage curve, services/model_curve.py, applied by the valuator).
The index snapshot holds the widest step's cars, each tagged with the narrowest step it
qualifies for; the step is chosen per car at valuation time, AFTER its mileage filter,
so a high- or low-mileage car widens when the nearby-mileage pool is too thin.

These are ASKING prices of cars currently for sale, not sold prices. The valuation
converts them to an expected sale price with settings.ask_to_sale_factor.
"""
import re
from dataclasses import asdict, dataclass
from statistics import median
from urllib.parse import urlparse

from app.services.equivalents import ENGINE_TOLERANCE, Spec, spec_mismatch, spec_of

# Titles that mean the comparable is not a roadworthy car (whole-word, lowercased)
NOT_ROADWORTHY = [
    "spares", "repair", "repairs", "non runner", "non-runner", "not running", "project",
    "breaking", "salvage", "cat s", "cat n", "cat c", "cat d", "cat b", "write off",
    "written off", "engine fault", "gearbox fault", "needs work", "no mot", "damaged",
    "flood", "fire",
]
_NOT_ROADWORTHY_RE = re.compile(r"\b(" + "|".join(re.escape(t) for t in NOT_ROADWORTHY) + r")\b")

OUTLIER_LOW = 0.4
OUTLIER_HIGH = 2.5
MILEAGE_TOLERANCE = 0.4
DISAGREEMENT = 0.30

# Widening (TASK_042): (step name, year tolerance, engine tolerance), applied in order
# while fewer than MIN_MATCHED comparables match.
MIN_MATCHED = 5
WIDENING_STEPS = [
    ("exact", 1, ENGINE_TOLERANCE),
    ("year ±2", 2, ENGINE_TOLERANCE),
    ("engine ±20%", 2, 0.20),
]

SOURCE_LABELS = {
    "ebay.co.uk": "eBay", "ebay.com": "eBay", "autotrader.co.uk": "AutoTrader",
    "gumtree.com": "Gumtree", "motors.co.uk": "Motors.co.uk", "cargurus.co.uk": "CarGurus",
    "pistonheads.com": "PistonHeads", "carwow.co.uk": "Carwow",
}

IGNORED_LABELS = {
    "self": "was this car",
    "not_roadworthy": "spares, repair or damaged",
    "spec": "a different engine or version",
    "mismatch": "a different year or mileage",
    "farther": "further away in mileage",
    "outlier": "an unusual price",
    "duplicate": "listed twice",
}

_PRICE_RE = re.compile(r"£\s?(\d{1,3}(?:,\d{3})+|\d{3,6})(?!\d)")
_MILEAGE_RE = re.compile(r"(\d{1,3}(?:,\d{3})+|\d{4,6})\s?(?:miles|mi)\b", re.IGNORECASE)
_YEAR_RE = re.compile(r"\b(19[89]\d|20\d{2})\b")


@dataclass
class Comparable:
    """One comparable car for sale."""
    title: str
    price_pence: int
    url: str
    source: str            # domain, e.g. "autotrader.co.uk"
    year: int | None = None
    mileage: int | None = None
    engine_cc: int | None = None
    fuel: str | None = None
    transmission: str | None = None
    variant: str | None = None
    performance: bool = False
    origin: str | None = None   # "ebay" | "linkup" — which search found it
    step: str | None = None     # narrowest widening step it qualifies for (index snapshots)

    def as_dict(self) -> dict:
        d = asdict(self)
        d["source_label"] = source_label(self.source)
        return d

    @classmethod
    def from_dict(cls, d: dict) -> "Comparable":
        """From as_dict() output (or an older snapshot without spec fields)."""
        c = cls(**{k: d[k] for k in _FIELDS if k in d})
        c.performance = bool(c.performance)
        return c

    def spec(self) -> Spec:
        return Spec(variant=self.variant, engine_cc=self.engine_cc, fuel=self.fuel,
                    transmission=self.transmission, year=self.year, performance=bool(self.performance))

    def apply_spec(self, spec: Spec) -> None:
        """Fill the spec fields this comparable doesn't know yet."""
        self.engine_cc = self.engine_cc or spec.engine_cc
        self.fuel = self.fuel or spec.fuel
        self.transmission = self.transmission or spec.transmission
        self.variant = self.variant or spec.variant
        self.performance = bool(self.performance or spec.performance)


_FIELDS = set(Comparable.__dataclass_fields__)


def is_roadworthy_title(title: str) -> bool:
    return not _NOT_ROADWORTHY_RE.search((title or "").lower())


def domain_of(url: str) -> str:
    host = (urlparse(url).hostname or "").lower()
    return host[4:] if host.startswith("www.") else host


def source_label(domain: str) -> str:
    for known, label in SOURCE_LABELS.items():
        if domain == known or domain.endswith("." + known):
            return label
    return domain or "web"


def item_number(external_id: str | None) -> str | None:
    """eBay ids look like 'v1|336925176163|0'; the middle part appears in item URLs."""
    if not external_id:
        return None
    parts = external_id.split("|")
    return parts[1] if len(parts) >= 2 else external_id


def parse_linkup_results(results: list[dict], model: str, make: str | None = None) -> list[Comparable]:
    """
    One Comparable per raw LinkUp search result, only when it names the model and
    carries exactly one price. Results with no price or several distinct prices
    (list pages, finance quotes) are skipped. Year and mileage read when present;
    engine size, fuel, transmission, variant and performance badges are parsed from
    the title + snippet, with `make` (the subject's) as the make.
    """
    model_l = (model or "").lower().split()[0] if model else ""
    out: list[Comparable] = []
    for r in results:
        name = (r.get("name") or r.get("title") or "").strip()
        text = f"{name} {r.get('content') or ''}"
        url = r.get("url") or ""
        if not url or (model_l and model_l not in text.lower()):
            continue
        prices = {int(p.replace(",", "")) for p in _PRICE_RE.findall(text)}
        prices = {p for p in prices if 300 <= p <= 100_000}
        if len(prices) != 1:
            continue
        year_m = _YEAR_RE.search(text)
        miles = [int(m.replace(",", "")) for m in _MILEAGE_RE.findall(text)]
        miles = [m for m in miles if 0 < m < 500_000]
        spec = spec_of({}, text, make_hint=make)
        out.append(Comparable(
            title=name[:200] or url,
            price_pence=prices.pop() * 100,
            url=url,
            source=domain_of(url),
            year=int(year_m.group(1)) if year_m else None,
            mileage=miles[0] if len(miles) == 1 else None,
            engine_cc=spec.engine_cc,
            fuel=spec.fuel,
            transmission=spec.transmission,
            variant=spec.variant,
            performance=spec.performance,
            origin="linkup",
        ))
    return out


def _is_self(c: Comparable, self_item_number: str | None, self_url: str | None) -> bool:
    return bool((self_url and c.url.split("?")[0] == self_url.split("?")[0]) or
                (self_item_number and self_item_number in c.url))


def clean_comparables(
    comps: list[Comparable],
    *,
    self_item_number: str | None,
    self_url: str | None,
    year: int | None,
    mileage: int | None,
    subject: Spec | None = None,
    year_tolerance: int = 1,
    engine_tolerance: float = ENGINE_TOLERANCE,
) -> tuple[list[Comparable], dict[str, int]]:
    """
    Keep only roadworthy, comparable cars. Returns (used, ignored counts by reason).
    Order: self → not roadworthy → different engine or version (spec_mismatch against
    `subject`) → year/mileage mismatch → duplicate URL → price outlier.
    `mileage=None` skips the mileage rule (the valuation index picks by mileage later).
    """
    ignored = {k: 0 for k in IGNORED_LABELS}
    kept: list[Comparable] = []
    seen: set[str] = set()
    for c in comps:
        if _is_self(c, self_item_number, self_url):
            ignored["self"] += 1
            continue
        if _NOT_ROADWORTHY_RE.search(c.title.lower()):
            ignored["not_roadworthy"] += 1
            continue
        if spec_mismatch(subject, c.spec(), engine_tolerance):
            ignored["spec"] += 1
            continue
        if year and c.year and abs(c.year - year) > year_tolerance:
            ignored["mismatch"] += 1
            continue
        if mileage and c.mileage and abs(c.mileage - mileage) > MILEAGE_TOLERANCE * mileage:
            ignored["mismatch"] += 1
            continue
        key = c.url.split("?")[0]
        if key in seen:
            ignored["duplicate"] += 1
            continue
        seen.add(key)
        kept.append(c)

    if kept:
        mid = median(c.price_pence for c in kept)
        used = [c for c in kept if OUTLIER_LOW * mid <= c.price_pence <= OUTLIER_HIGH * mid]
        ignored["outlier"] = len(kept) - len(used)
    else:
        used = []
    return used, {k: v for k, v in ignored.items() if v}


def clean_with_widening(
    ebay: list[Comparable],
    linkup: list[Comparable],
    *,
    subject: Spec | None,
    self_item_number: str | None,
    self_url: str | None,
    year: int | None,
    mileage: int | None = None,
) -> dict:
    """
    clean_comparables() on both sources, widening while fewer than MIN_MATCHED cars match:
    exact (year ±1, engine ±10%) → year ±2 → engine ±20%. Returns
    {"ebay", "linkup", "ignored", "step"} for the first step with enough cars, else the last.
    """
    result: dict = {}
    for step, year_tol, engine_tol in WIDENING_STEPS:
        kwargs = dict(self_item_number=self_item_number, self_url=self_url, year=year, mileage=mileage,
                      subject=subject, year_tolerance=year_tol, engine_tolerance=engine_tol)
        e_used, e_ign = clean_comparables(ebay, **kwargs)
        l_used, l_ign = clean_comparables(linkup, **kwargs)
        result = {"ebay": e_used, "linkup": l_used, "ignored": merge_ignored(e_ign, l_ign), "step": step}
        if len({c.url.split("?")[0] for c in e_used + l_used}) >= MIN_MATCHED:
            break
    return result


def _url_key(c: Comparable) -> str:
    return c.url.split("?")[0]


def _step_index(step: str | None) -> int:
    """Position of a widening step; untagged (pre-fix snapshots) qualifies at every step."""
    if step is None:
        return 0
    for i, (name, _y, _e) in enumerate(WIDENING_STEPS):
        if name == step:
            return i
    return len(WIDENING_STEPS) - 1


def _pick_step(
    comps: list[Comparable],
    mileage: int | None,
    max_n: int,
) -> tuple[int, list[Comparable], dict[str, int]]:
    """
    The narrowest widening step whose tagged comparables leave ≥ MIN_MATCHED cars after
    the mileage filter (nearest_mileage), else the widest.
    Returns (step index, picked cars, mileage-ignored counts).
    """
    picked: list[Comparable] = []
    ignored: dict[str, int] = {}
    for i in range(len(WIDENING_STEPS)):
        pool = [c for c in comps if _step_index(c.step) <= i]
        picked, ignored = nearest_mileage(pool, mileage, max_n)
        if len({_url_key(c) for c in picked}) >= MIN_MATCHED:
            return i, picked, ignored
    return len(WIDENING_STEPS) - 1, picked, ignored


def clean_for_index(
    ebay: list[Comparable],
    linkup: list[Comparable],
    *,
    subject: Spec | None,
    self_item_number: str | None,
    self_url: str | None,
    year: int | None,
) -> dict:
    """
    The valuation_index pool of an equivalent: clean_comparables() at the WIDEST step
    (no mileage rule — the index serves every mileage), each car tagged (`step`) with the
    narrowest step whose cleaning keeps it. Returns {"comps", "ignored", "step"}, where
    "step" is the step a car of unknown mileage would use.
    """
    first_step: dict[str, str] = {}
    widest: list[Comparable] = []
    widest_ignored: dict[str, int] = {}
    for step, year_tol, engine_tol in WIDENING_STEPS:
        kwargs = dict(self_item_number=self_item_number, self_url=self_url, year=year, mileage=None,
                      subject=subject, year_tolerance=year_tol, engine_tolerance=engine_tol)
        e_used, e_ign = clean_comparables(ebay, **kwargs)
        l_used, l_ign = clean_comparables(linkup, **kwargs)
        for c in e_used + l_used:
            first_step.setdefault(_url_key(c), step)
        widest, widest_ignored = e_used + l_used, merge_ignored(e_ign, l_ign)
    for c in widest:
        c.step = first_step[_url_key(c)]
    i, _picked, _ign = _pick_step(widest, None, len(widest))
    return {"comps": widest, "ignored": widest_ignored, "step": WIDENING_STEPS[i][0]}


def merge_ignored(*dicts: dict[str, int]) -> dict[str, int]:
    out: dict[str, int] = {}
    for d in dicts:
        for k, v in d.items():
            out[k] = out.get(k, 0) + v
    return out


def nearest_mileage(
    comps: list[Comparable],
    mileage: int | None,
    max_n: int,
) -> tuple[list[Comparable], dict[str, int]]:
    """
    The comparables closest in mileage to the subject. Mileage unknown → all of them.
    Known: drop cars outside ±40% ("mismatch") and keep the nearest max_n (cars of
    unknown mileage rank after those of known mileage); the rest are "farther".
    """
    if not mileage:
        return list(comps), {}
    within = [c for c in comps if not c.mileage or abs(c.mileage - mileage) <= MILEAGE_TOLERANCE * mileage]
    ranked = sorted(within, key=lambda c: (c.mileage is None, abs((c.mileage or 0) - mileage)))
    kept = ranked[:max_n]
    ignored = {"mismatch": len(comps) - len(within), "farther": len(ranked) - len(kept)}
    return kept, {k: v for k, v in ignored.items() if v}


def value_from_snapshot(
    snapshot: list[dict],
    snapshot_ignored: dict[str, int],
    *,
    mileage: int | None,
    self_item_number: str | None,
    self_url: str | None,
    factor: float,
    max_n: int,
    extra_evidence: dict | None = None,
    stored_step: str | None = None,
) -> dict:
    """
    One valuation from a valuation_index snapshot (the equivalent's clean comparables):
    drop this car itself, choose the narrowest widening step that leaves ≥ MIN_MATCHED
    cars within this car's mileage range (_pick_step), pick the nearest-mileage cars,
    combine. Makes no API calls. Snapshots written before the cars were tagged with a
    step use all their cars and `stored_step`. The step used is returned in
    result["step"] and evidence["widening_step"].
    `snapshot_ignored` uses reason keys (IGNORED_LABELS), not plain-English labels.
    """
    ignored = dict(snapshot_ignored or {})
    kept: list[Comparable] = []
    for c in (Comparable.from_dict(d) for d in snapshot):
        if _is_self(c, self_item_number, self_url):
            ignored["self"] = ignored.get("self", 0) + 1
            continue
        kept.append(c)
    if any(c.step for c in kept):
        i, picked, mileage_ignored = _pick_step(kept, mileage, max_n)
        step = WIDENING_STEPS[i][0]
        for c in kept:
            if _step_index(c.step) > i:
                # Needed a wider step than the one used: a year further out, or a bigger engine gap
                reason = "mismatch" if c.step == "year ±2" else "spec"
                ignored[reason] = ignored.get(reason, 0) + 1
    else:
        step = stored_step
        picked, mileage_ignored = nearest_mileage(kept, mileage, max_n)
    ignored = merge_ignored(ignored, mileage_ignored)
    ebay = [c for c in picked if _origin(c) == "ebay"]
    linkup = [c for c in picked if _origin(c) != "ebay"]
    result = combine_valuation(ebay, linkup, ignored, factor)
    result["evidence"].update(extra_evidence or {})
    if step is not None:
        result["evidence"]["widening_step"] = step
    result["step"] = step
    return result


def _origin(c: Comparable) -> str:
    return c.origin or ("ebay" if source_label(c.source) == "eBay" else "linkup")


def _confidence(n: int) -> str:
    return "high" if n >= 8 else "medium" if n >= 3 else "low"


def _downgrade(conf: str) -> str:
    return {"high": "medium", "medium": "low"}.get(conf, "low")


def combine_valuation(
    ebay: list[Comparable],
    linkup: list[Comparable],
    ignored: dict[str, int],
    factor: float,
) -> dict:
    """
    One market value from cleaned comparables of both sources.
    Median asking price of the pool × factor = expected sale price.
    Confidence from pool size, one level lower when eBay and LinkUp (each ≥ 3)
    disagree by more than 30%. Returns the value fields plus the evidence snapshot.
    """
    pool: list[Comparable] = []
    seen: set[str] = set()
    for c in ebay + linkup:
        key = c.url.split("?")[0]
        if key not in seen:
            seen.add(key)
            pool.append(c)

    if not pool:
        return {
            "median_value_pence": 0, "low_value_pence": 0, "high_value_pence": 0,
            "confidence": "low", "comp_count": 0, "source": "none", "disagree": False,
            "evidence": {"used": [], "ignored": _ignored_text(ignored), "median_asking_pence": 0,
                         "factor": factor, "disagree": False},
        }

    prices = [c.price_pence for c in pool]
    median_ask = int(median(prices))
    confidence = _confidence(len(pool))
    disagree = False
    if len(ebay) >= 3 and len(linkup) >= 3:
        e_med, l_med = median(c.price_pence for c in ebay), median(c.price_pence for c in linkup)
        if abs(e_med - l_med) / max(e_med, l_med) > DISAGREEMENT:
            disagree = True
            confidence = _downgrade(confidence)

    source = "combined" if ebay and linkup else "ebay_asking" if ebay else "linkup_asking"
    used = sorted(pool, key=lambda c: c.price_pence)
    return {
        "median_value_pence": int(round(median_ask * factor)),
        "low_value_pence": int(round(min(prices) * factor)),
        "high_value_pence": int(round(max(prices) * factor)),
        "confidence": confidence,
        "comp_count": len(pool),
        "source": source,
        "disagree": disagree,
        "evidence": {
            "used": [c.as_dict() for c in used],
            "ignored": _ignored_text(ignored),
            "median_asking_pence": median_ask,
            "factor": factor,
            "disagree": disagree,
        },
    }


def _ignored_text(ignored: dict[str, int]) -> dict[str, int]:
    """Reason keys → plain-English labels, for the app."""
    return {IGNORED_LABELS.get(k, k): v for k, v in ignored.items() if v}
