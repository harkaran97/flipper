"""
comparables.py

Turns raw comparable listings (eBay Browse results, LinkUp search results) and sold
evidence (services/sold_tracker.py) into one honest market value. Every computation
lives here, as pure functions: the external APIs only supply raw listings.

Pipeline:  raw results → Comparable → clean_for_index() → (valuation_index snapshot)
           → value_from_snapshot(): re-decode + match → tier + nearest-mileage pick
           → outlier band → combine_valuation() → sold / mixed / asking price basis

Matching (services/vehicle_identity): every comparable is decoded into a
VehicleIdentity from its TITLE plus its stored spec columns as specifics — stored
variant / performance flags are never trusted, and comparables loaded from any
snapshot or cache are re-decoded every time. vehicle_identity.compare grades each one
against the subject: exact / close / loose / reject. A valuation uses exact matches;
with fewer than MIN_MATCHED (after the mileage pick and outlier band) it widens to
close, then loose (→ the model's age/mileage curve, services/model_curve.py, applied
by the valuator). The tier used is evidence["widening_step"]. Rejected comparables
are counted in "ignored" with a plain-English reason.

Comparables are ASKING prices of cars for sale. With no sold evidence the value is
the median asking price × the ask-to-sale factor. Matched sold evidence (real eBay
sales, delisted cars that probably sold) is pooled with the asking prices by
sold_tracker.pick_price_basis(): "sold", "mixed" or "asking".
"""
import re
from dataclasses import dataclass, field, fields
from statistics import median
from urllib.parse import urlparse

from app.services.equivalents import Spec, comparable_specifics, display_names, spec_identity, spec_of
from app.services.sold_tracker import ASKING, asking_observation, estimate_sale_price, pick_price_basis
from app.services.vehicle_identity import MatchResult, VehicleIdentity, compare, tier_rank

# Titles that mean the comparable is not a roadworthy car (whole-word, lowercased)
NOT_ROADWORTHY = [
    "spares", "repair", "repairs", "non runner", "non-runner", "not running", "project",
    "breaking", "salvage", "cat s", "cat n", "cat c", "cat d", "cat b", "write off",
    "written off", "engine fault", "gearbox fault", "needs work", "no mot", "damaged",
    "flood", "fire",
]
_NOT_ROADWORTHY_RE = re.compile(r"\b(" + "|".join(re.escape(t) for t in NOT_ROADWORTHY) + r")\b")

OUTLIER_LOW = 0.6
OUTLIER_HIGH = 1.6
MILEAGE_TOLERANCE = 0.4
DISAGREEMENT = 0.30

MIN_MATCHED = 5
TIERS = ("exact", "close", "loose")   # widening order (vehicle_identity match tiers)

SOURCE_LABELS = {
    "ebay.co.uk": "eBay", "ebay.com": "eBay", "autotrader.co.uk": "AutoTrader",
    "gumtree.com": "Gumtree", "motors.co.uk": "Motors.co.uk", "cargurus.co.uk": "CarGurus",
    "pistonheads.com": "PistonHeads", "carwow.co.uk": "Carwow",
}

IGNORED_LABELS = {
    "self": "was this car",
    "not_roadworthy": "spares, repair or damaged",
    "version": "a different version (GTI, R…)",
    "generation": "a different generation",
    "trim": "a different trim level",
    "spec": "a different engine or fuel",
    "model": "a different or unknown model",
    "unclear": "too little detail to be sure it matches",
    "mismatch": "a different year or mileage",
    "farther": "further away in mileage",
    "outlier": "an unusual price",
    "duplicate": "listed twice",
}

_PRICE_RE = re.compile(r"£\s?(\d{1,3}(?:,\d{3})+|\d{3,6})(?!\d)")
_MILEAGE_RE = re.compile(r"(\d{1,3}(?:,\d{3})+|\d{4,6})\s?(?:miles|mi)\b", re.IGNORECASE)
_YEAR_RE = re.compile(r"\b(19[89]\d|20\d{2})\b")
_TIER_PREFIX_RE = re.compile(r"^(exact|close|loose|reject): ")
_PERF_CLASS_RE = re.compile(r"is a (hot|super) car")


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
    variant: str | None = None     # display-only model code ("120d", "TDI")
    performance: bool = False      # a hot / super car (from the decoded identity)
    origin: str | None = None      # "ebay" | "linkup" — which search found it
    generation: str | None = None  # display name from the decoded identity: "Mk6", "Mk5/Mk6"
    trim: str | None = None        # display name: "GT", "GTI", "M Sport"
    tier: str | None = None        # match tier against the subject it was matched to
    downgrade: str | None = None   # IGNORED_LABELS key of why it isn't an exact match
    identity: VehicleIdentity | None = field(default=None, repr=False, compare=False)

    def as_dict(self) -> dict:
        d = {f: getattr(self, f) for f in _FIELDS}
        d["source_label"] = source_label(self.source)
        return d

    @classmethod
    def from_dict(cls, d: dict) -> "Comparable":
        """From as_dict() output (or an older snapshot); the identity is re-decoded later."""
        c = cls(**{k: d[k] for k in _FIELDS if k in d})
        c.performance = bool(c.performance)
        return c


_FIELDS = tuple(f.name for f in fields(Comparable) if f.name != "identity")


def identify(c: Comparable, make_hint: str | None, extra: dict | None = None) -> VehicleIdentity:
    """
    Decode `c` from its title + stored spec columns (+ `extra` eBay item specifics) and
    fill its spec / display fields from the result. The stored variant and performance
    flag are replaced, never trusted.
    """
    spec = spec_of(comparable_specifics(c.year, c.engine_cc, c.fuel, c.transmission, **(extra or {})),
                   c.title, make_hint=make_hint)
    ident = spec.identity
    c.identity = ident
    c.year = c.year or ident.year
    c.engine_cc = c.engine_cc or ident.engine_cc
    c.fuel = ident.fuel or c.fuel
    c.transmission = c.transmission or ident.transmission
    c.variant = spec.variant
    c.performance = spec.performance
    c.generation, c.trim = display_names(ident)
    return ident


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
    (list pages, finance quotes) are skipped. Year and mileage read when present; the
    identity (and engine, fuel, transmission) is decoded from title + snippet with
    `make` (the subject's) as the make hint.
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
        c = Comparable(
            title=name[:200] or url,
            price_pence=prices.pop() * 100,
            url=url,
            source=domain_of(url),
            year=int(year_m.group(1)) if year_m else None,
            mileage=miles[0] if len(miles) == 1 else None,
            engine_cc=spec.engine_cc,
            fuel=spec.fuel,
            transmission=spec.transmission,
            origin="linkup",
        )
        out.append(c)
    return out


def _is_self(c: Comparable, self_item_number: str | None, self_url: str | None) -> bool:
    return _url_is_self(c.url, self_item_number, self_url)


def _url_is_self(url: str, self_item_number: str | None, self_url: str | None) -> bool:
    return bool((self_url and url.split("?")[0] == self_url.split("?")[0]) or
                (self_item_number and self_item_number in url))


def _url_key(c: Comparable) -> str:
    return c.url.split("?")[0]


def reason_category(reason: str) -> str:
    """One matching.compare reason → an IGNORED_LABELS key."""
    r = _TIER_PREFIX_RE.sub("", reason or "")
    if r.startswith(("make", "model")):
        return "model"
    if "performance model" in r or _PERF_CLASS_RE.search(r):
        return "version"
    if r.startswith("subject is a ") and "comparable trim unknown" in r and "warm" not in r:
        return "version"
    if "generation" in r:
        return "generation"
    if "unknown" in r:
        return "unclear"
    if r.startswith("year"):
        return "mismatch"
    if r.startswith(("fuel", "engine", "transmission")):
        return "spec"
    if "trim" in r or "warm" in r:
        return "trim"
    return "unclear"


def match_category(result: MatchResult) -> str | None:
    """Why a match isn't exact: the category of the reason that set its tier (None if exact)."""
    if result.tier == "exact":
        return None
    prefix = f"{result.tier}: "
    deciding = next((r for r in result.reasons if r.startswith(prefix)), None)
    if deciding is None:
        deciding = result.reasons[-1] if result.reasons else ""
    return reason_category(deciding)


def _bump(ignored: dict[str, int], key: str, n: int = 1) -> None:
    ignored[key] = ignored.get(key, 0) + n


def match_comparables(
    comps: list[Comparable],
    subject: Spec,
    *,
    self_item_number: str | None,
    self_url: str | None,
    make_hint: str | None,
    reidentify: bool = True,
) -> tuple[list[Comparable], dict[str, int], list[tuple[Comparable, str]]]:
    """
    Order: the car itself → not roadworthy → re-decode + compare against the subject
    (reject → ignored by reason) → duplicate URL. Kept comparables carry their `tier`
    and `downgrade`. Returns (kept, ignored counts, rejected (comparable, reason)).
    `reidentify=False` keeps an identity decoded moments ago (with eBay item specifics).
    """
    subj = spec_identity(subject)
    ignored: dict[str, int] = {}
    kept: list[Comparable] = []
    rejected: list[tuple[Comparable, str]] = []
    seen: set[str] = set()
    for c in comps:
        if _is_self(c, self_item_number, self_url):
            _bump(ignored, "self")
            continue
        if not is_roadworthy_title(c.title):
            _bump(ignored, "not_roadworthy")
            continue
        if reidentify or c.identity is None:
            identify(c, make_hint)
        result = compare(subj, c.identity)
        if result.tier == "reject":
            reason = result.reasons[-1] if result.reasons else "reject"
            _bump(ignored, match_category(result) or "unclear")
            rejected.append((c, reason))
            continue
        key = _url_key(c)
        if key in seen:
            _bump(ignored, "duplicate")
            continue
        seen.add(key)
        c.tier, c.downgrade = result.tier, match_category(result)
        kept.append(c)
    return kept, ignored, rejected


def drop_outliers(comps: list[Comparable]) -> tuple[list[Comparable], int]:
    """Cars priced inside OUTLIER_LOW–OUTLIER_HIGH × the median; returns (kept, dropped count)."""
    if not comps:
        return [], 0
    mid = median(c.price_pence for c in comps)
    kept = [c for c in comps if OUTLIER_LOW * mid <= c.price_pence <= OUTLIER_HIGH * mid]
    return kept, len(comps) - len(kept)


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
    ranked = sorted(within, key=lambda c: (c.mileage is None, abs((c.mileage or 0) - mileage), _url_key(c)))
    kept = ranked[:max_n]
    ignored = {"mismatch": len(comps) - len(within), "farther": len(ranked) - len(kept)}
    return kept, {k: v for k, v in ignored.items() if v}


def select_tier(
    comps: list[Comparable],
    mileage: int | None,
    max_n: int,
) -> tuple[str | None, list[Comparable], dict[str, int]]:
    """
    The tightest tier (exact → close → loose) whose comparables leave ≥ MIN_MATCHED cars
    after the mileage pick (nearest_mileage) and the outlier band, else loose.
    Comparables of wider tiers than the one used are counted as ignored with their
    downgrade reason. Returns (tier or None when there is nothing, used cars, ignored).
    """
    if not comps:
        return None, [], {}
    tier, used, ignored = TIERS[-1], [], {}
    for t in TIERS:
        pool = [c for c in comps if tier_rank(c.tier or "loose") <= tier_rank(t)]
        picked, mileage_ignored = nearest_mileage(pool, mileage, max_n)
        used, n_outliers = drop_outliers(picked)
        tier, ignored = t, dict(mileage_ignored)
        if n_outliers:
            ignored["outlier"] = n_outliers
        if len({_url_key(c) for c in used}) >= MIN_MATCHED:
            break
    for c in comps:
        if tier_rank(c.tier or "loose") > tier_rank(tier):
            _bump(ignored, c.downgrade or "unclear")
    return tier, used, ignored


def clean_for_index(
    ebay: list[Comparable],
    linkup: list[Comparable],
    *,
    subject: Spec,
    self_item_number: str | None,
    self_url: str | None,
    make_hint: str | None = None,
    reidentify: bool = True,
) -> dict:
    """
    The valuation_index pool of an equivalent: every comparable that is not the car
    itself, roadworthy, not a duplicate and not rejected by vehicle_identity.compare
    (no mileage rule — the index serves every mileage). Returns {"comps", "ignored",
    "rejected", "step"}, where "step" is the tier a car of unknown mileage would use.
    """
    kept, ignored, rejected = match_comparables(
        ebay + linkup, subject, self_item_number=self_item_number, self_url=self_url,
        make_hint=make_hint or subject.make, reidentify=reidentify)
    tier, _used, _ign = select_tier(kept, None, len(kept))
    return {"comps": kept, "ignored": ignored, "rejected": rejected, "step": tier}


def merge_ignored(*dicts: dict[str, int]) -> dict[str, int]:
    out: dict[str, int] = {}
    for d in dicts:
        for k, v in d.items():
            out[k] = out.get(k, 0) + v
    return out


def value_from_snapshot(
    snapshot: list[dict],
    snapshot_ignored: dict[str, int],
    *,
    subject: Spec,
    mileage: int | None,
    self_item_number: str | None,
    self_url: str | None,
    factor: float,
    max_n: int,
    make_hint: str | None = None,
    extra_evidence: dict | None = None,
    sold: list | None = None,
    min_sold: int | None = None,
    delisted_factor: float | None = None,
) -> dict:
    """
    One valuation from a valuation_index snapshot (the equivalent's clean comparables):
    re-decode and re-match every car against `subject` (stored flags never count), drop
    this car itself, choose the tightest tier that leaves ≥ MIN_MATCHED cars within this
    car's mileage range (select_tier), combine. `sold` (SoldObservation list, optional)
    is matched the same way and pooled by apply_sold_evidence. Makes no API calls.
    The tier used is result["step"] and evidence["widening_step"].
    `snapshot_ignored` uses reason keys (IGNORED_LABELS), not plain-English labels.
    """
    comps = [Comparable.from_dict(d) for d in snapshot]
    kept, ignored, _rejected = match_comparables(
        comps, subject, self_item_number=self_item_number, self_url=self_url,
        make_hint=make_hint or subject.make)
    tier, used, select_ignored = select_tier(kept, mileage, max_n)
    ignored = merge_ignored(snapshot_ignored or {}, ignored, select_ignored)
    ebay = [c for c in used if _origin(c) == "ebay"]
    linkup = [c for c in used if _origin(c) != "ebay"]
    result = combine_valuation(ebay, linkup, ignored, factor)
    result["evidence"].update(extra_evidence or {})
    result["evidence"]["widening_step"] = tier
    result["step"] = tier
    if sold:
        result = apply_sold_evidence(
            result, used, sold, subject, tier, mileage=mileage, self_item_number=self_item_number,
            self_url=self_url, factor=factor, make_hint=make_hint or subject.make, min_sold=min_sold,
            delisted_factor=delisted_factor)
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
    One market value from cleaned comparables of both sources (asking price basis).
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
                         "factor": factor, "disagree": False, "price_basis": "asking",
                         "median_value_pence": 0, "sold_count": 0, "probably_sold_count": 0,
                         "asking_count": 0},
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
    used = sorted(pool, key=lambda c: (c.price_pence, _url_key(c)))
    value = int(round(median_ask * factor))
    return {
        "median_value_pence": value,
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
            "price_basis": "asking",
            "median_value_pence": value,
            "sold_count": 0,
            "probably_sold_count": 0,
            "asking_count": len(pool),
        },
    }


def _sold_dict(obs, ident: VehicleIdentity, tier: str, estimate: int) -> dict:
    gen, trim = display_names(ident)
    price = obs.sold_price_pence if obs.end_reason == "sold" else obs.last_asking_pence
    src = domain_of(obs.url) or obs.source
    return {
        "title": obs.title, "price_pence": price, "url": obs.url, "source": src,
        "source_label": source_label(src), "year": obs.year or ident.year, "mileage": obs.mileage,
        "engine_cc": obs.engine_cc or ident.engine_cc, "fuel": ident.fuel or obs.fuel,
        "transmission": obs.transmission or ident.transmission, "variant": None,
        "performance": ident.performance in ("hot", "super"), "origin": "sold", "generation": gen,
        "trim": trim, "tier": tier, "downgrade": None, "end_reason": obs.end_reason,
        "estimate_pence": estimate,
    }


def apply_sold_evidence(
    result: dict,
    used: list[Comparable],
    sold: list,
    subject: Spec,
    tier: str | None,
    *,
    mileage: int | None,
    self_item_number: str | None,
    self_url: str | None,
    factor: float,
    make_hint: str | None,
    min_sold: int | None = None,
    delisted_factor: float | None = None,
) -> dict:
    """
    Pool matched sold evidence with the asking comparables a valuation used.

    Each SoldObservation is decoded from its title + spec columns and compared with
    the subject exactly like an asking comparable: it must be the same car at `tier` or
    tighter (any usable tier when no asking comparable matched), within ±40% mileage,
    not this car, one per URL, and its sale-price estimate within the outlier band of
    the pool's median estimate. The used asking cars become asking observations, and
    sold_tracker.pick_price_basis() picks the basis: "sold" (≥ min_sold real sales),
    "mixed" or "asking". With no matched sold car `result` is returned with only the
    sold evidence that was ignored added — the value stays median ask × factor.
    """
    subj = spec_identity(subject)
    max_rank = tier_rank(tier) if tier else tier_rank("loose")
    ignored: dict[str, int] = {}
    matched: list[tuple] = []
    seen: set[str] = set()
    for obs in sold:
        if not obs.url or _url_is_self(obs.url, self_item_number, self_url):
            _bump(ignored, "self")
            continue
        if not is_roadworthy_title(obs.title):
            _bump(ignored, "not_roadworthy")
            continue
        ident = spec_of(comparable_specifics(obs.year, obs.engine_cc, obs.fuel, obs.transmission),
                        obs.title, make_hint=make_hint).identity
        r = compare(subj, ident)
        if r.tier == "reject" or tier_rank(r.tier) > max_rank:
            _bump(ignored, match_category(r) or "unclear")
            continue
        if mileage and obs.mileage and abs(obs.mileage - mileage) > MILEAGE_TOLERANCE * mileage:
            _bump(ignored, "mismatch")
            continue
        estimate = estimate_sale_price(obs, ask_to_sale_factor=factor, delisted_to_sale_factor=delisted_factor)
        key = obs.url.split("?")[0]
        if estimate is None or key in seen:
            _bump(ignored, "duplicate" if key in seen else "unclear")
            continue
        seen.add(key)
        matched.append((obs, ident, r.tier, estimate))

    if matched:
        reference = median([e for *_x, e in matched] + [c.price_pence * factor for c in used])
        in_band = [m for m in matched if OUTLIER_LOW * reference <= m[3] <= OUTLIER_HIGH * reference]
        if len(in_band) < len(matched):
            _bump(ignored, "outlier", len(matched) - len(in_band))
        matched = in_band

    evidence = result["evidence"]
    evidence["sold_ignored"] = _ignored_text(ignored)
    if not matched:
        return result

    sold_urls = {m[0].url.split("?")[0] for m in matched}
    asking = [c for c in used if _url_key(c) not in sold_urls]
    observations = [m[0] for m in matched] + [
        asking_observation(c.title, c.price_pence, c.url, c.source, year=c.year, mileage=c.mileage)
        for c in asking]
    basis = pick_price_basis(observations, min_sold=min_sold, ask_to_sale_factor=factor,
                             delisted_to_sale_factor=delisted_factor)
    by_url_sold = {m[0].url: m for m in matched}
    by_url_ask = {c.url: c for c in asking}
    rows = []
    for item in basis.items:
        obs = item.observation
        if obs.end_reason == ASKING:
            d = by_url_ask[obs.url].as_dict()
            d.update(end_reason=ASKING, estimate_pence=item.estimate_pence)
        else:
            m = by_url_sold[obs.url]
            d = _sold_dict(m[0], m[1], m[2], item.estimate_pence)
        rows.append(d)
    rows.sort(key=lambda d: (d["price_pence"] or 0, d["url"]))
    estimates = [item.estimate_pence for item in basis.items]
    confidence = _confidence(len(rows))
    if result.get("disagree") and basis.basis != "sold":
        confidence = _downgrade(confidence)
    evidence.update({
        "used": rows,
        "price_basis": basis.basis,
        "median_value_pence": basis.value_pence,
        "sold_count": basis.sold_count,
        "probably_sold_count": basis.probably_sold_count,
        "asking_count": basis.asking_count if basis.basis != "sold" else 0,
    })
    result.update({
        "median_value_pence": basis.value_pence,
        "low_value_pence": min(estimates),
        "high_value_pence": max(estimates),
        "confidence": confidence,
        "comp_count": len(rows),
        "source": "ebay_sold" if basis.basis == "sold" else "sold_and_asking",
    })
    return result


def _ignored_text(ignored: dict[str, int]) -> dict[str, int]:
    """Reason keys → plain-English labels, for the app."""
    return {IGNORED_LABELS.get(k, k): v for k, v in ignored.items() if v}
