"""
model_curve.py

The last valuation widening step (TASK_042 W1): when a car still has fewer than
MIN_MATCHED comparables after the exact → close → loose match tiers, estimate its
asking price from its MODEL FAMILY across years and mileages, or not at all.

Pure functions only, deterministic, no dependencies beyond the standard library:
- curve_pool(subject, candidates, …)  -> (points, ignored)  who may be on the curve
- fit_curve(points)                   -> Fit                ln(price) ~ age + mileage (OLS)
- value_from_curve(subject, …)        -> (result | None, rejection reason | None)
- apply_model_curve(result, …)        -> the curve result when the equivalent is thin
                                         and every guard passes, else `result` unchanged

Pool: every candidate is re-decoded from its title + stored spec columns
(services/vehicle_identity — stored flags are never trusted) and must pass
vehicle_identity.compare against the subject at "loose" or better with the year gap
ignored (the curve spans years): same make, model, performance model and class, same
generation (or one of the subject's year-derived candidates), engine within 20%,
neighbouring trim. The fuel must be known and equal on both. Year within subject ±5,
year and mileage known, one per URL, never the car itself. The candidates are the
equivalent's valuation_index snapshot plus Flipper's own comparable_listings rows seen
in the last CURVE_LOOKBACK_DAYS — the caller loads them.

Guards (any failure → no curve value; the car keeps the value it had, i.e. stays
excluded as before): ≥ CURVE_MIN_POINTS cars, ≥ CURVE_MIN_YEARS distinct years, the
subject's year and mileage inside the observed ranges (no extrapolation), age and
mileage slopes ≤ 0, and residual standard error on ln(price) ≤ CURVE_MAX_RMSE.

The fitted value is an ASKING price; ASK_TO_SALE_FACTOR converts it exactly as for
comparables. All money is integer pence. Confidence is "medium" at most.
"""
import logging
import math
from dataclasses import dataclass, replace

from app.services.comparables import (
    MIN_MATCHED,
    Comparable,
    _ignored_text,
    _is_self,
    _origin,
    _url_key,
    identify,
    is_roadworthy_title,
    match_category,
)
from app.services.equivalents import Spec, spec_identity
from app.services.vehicle_identity import compare

logger = logging.getLogger(__name__)

CURVE_STEP = "model curve"
CURVE_YEAR_RANGE = 5          # subject year ± this
CURVE_MIN_POINTS = 10
CURVE_MIN_YEARS = 3
CURVE_MAX_RMSE = 0.25         # residual standard error on ln(price)
CURVE_LOOKBACK_DAYS = 90      # comparable_listings rows seen within this many days
MILEAGE_UNIT = 10_000


@dataclass
class Fit:
    """ln(price) = intercept + age_slope · age + mileage_slope · (miles / 10,000)."""
    intercept: float
    age_slope: float        # per year older (age = subject year − car year)
    mileage_slope: float    # per 10,000 miles
    rmse: float             # residual standard error, sqrt(SSR / (n − 3))
    n: int

    def predict_ln(self, age: float, mileage: int) -> float:
        return self.intercept + self.age_slope * age + self.mileage_slope * (mileage / MILEAGE_UNIT)


def _solve3(a: list[list[float]], b: list[float]) -> list[float] | None:
    """Gaussian elimination with partial pivoting for a 3×3 system; None when singular."""
    m = [row[:] + [rhs] for row, rhs in zip(a, b)]
    for col in range(3):
        pivot = max(range(col, 3), key=lambda r: abs(m[r][col]))
        if abs(m[pivot][col]) < 1e-9:
            return None
        m[col], m[pivot] = m[pivot], m[col]
        for r in range(3):
            if r != col:
                f = m[r][col] / m[col][col]
                for k in range(col, 4):
                    m[r][k] -= f * m[col][k]
    return [m[i][3] / m[i][i] for i in range(3)]


def fit_curve(points: list[tuple[float, int, int]]) -> Fit | None:
    """
    Ordinary least squares of ln(price) on age (years) and mileage (10k miles).
    `points` are (age, mileage, price_pence). None when the system is singular
    (e.g. every car the same age, or mileage a straight function of age) or n ≤ 3.
    Predictors are centred before solving, for numerical stability.
    """
    n = len(points)
    if n <= 3:
        return None
    xs = [(float(a), m / MILEAGE_UNIT) for a, m, _p in points]
    ys = [math.log(p) for _a, _m, p in points]
    ma = sum(x[0] for x in xs) / n
    mm = sum(x[1] for x in xs) / n
    my = sum(ys) / n
    caa = sum((a - ma) ** 2 for a, _ in xs)
    cmm = sum((m - mm) ** 2 for _, m in xs)
    cam = sum((a - ma) * (m - mm) for a, m in xs)
    cay = sum((a - ma) * (y - my) for (a, _), y in zip(xs, ys))
    cmy = sum((m - mm) * (y - my) for (_, m), y in zip(xs, ys))
    sol = _solve3([[float(n), 0.0, 0.0], [0.0, caa, cam], [0.0, cam, cmm]], [0.0, cay, cmy])
    if sol is None:
        return None
    _zero, b_age, b_mil = sol
    intercept = my - b_age * ma - b_mil * mm
    ssr = sum((y - (intercept + b_age * a + b_mil * m)) ** 2 for (a, m), y in zip(xs, ys))
    return Fit(intercept=intercept, age_slope=b_age, mileage_slope=b_mil,
               rmse=math.sqrt(ssr / (n - 3)), n=n)


def curve_pool(
    subject: Spec,
    candidates: list[tuple[Comparable, str | None, str | None]],
    *,
    self_item_number: str | None,
    self_url: str | None,
) -> tuple[list[Comparable], dict[str, int]]:
    """
    The cars that may be on the subject's model curve (see the module docstring).
    `candidates` are (comparable, make, model) in priority order (snapshot first); the
    make is the decode hint; the first of each URL is kept. Returns (cars sorted by URL, ignored counts by IGNORED_LABELS key).
    """
    ignored: dict[str, int] = {}

    def skip(reason: str) -> None:
        ignored[reason] = ignored.get(reason, 0) + 1

    subj = spec_identity(subject)
    kept: dict[str, Comparable] = {}
    for c, make, _model in candidates:
        if _is_self(c, self_item_number, self_url):
            skip("self")
            continue
        if not is_roadworthy_title(c.title):
            skip("not_roadworthy")
            continue
        if c.price_pence <= 0 or not c.year or not c.mileage:
            skip("mismatch")
            continue
        ident = identify(c, make or subject.make)
        if abs(c.year - subject.year) > CURVE_YEAR_RANGE:
            skip("mismatch")
            continue
        match = compare(replace(subj, year=c.year), ident)
        if match.tier == "reject":
            skip(match_category(match) or "unclear")
            continue
        if not ident.fuel or ident.fuel != subject.fuel:
            skip("spec")
            continue
        key = _url_key(c)
        if key in kept:
            skip("duplicate")
            continue
        kept[key] = c
    return [kept[k] for k in sorted(kept)], ignored


def value_from_curve(
    subject: Spec,
    mileage: int | None,
    candidates: list[tuple[Comparable, str | None, str | None]],
    *,
    self_item_number: str | None,
    self_url: str | None,
    factor: float,
) -> tuple[dict | None, str | None]:
    """
    The model-curve valuation of the subject, or (None, reason) when any guard fails.
    The result has the same shape as combine_valuation()'s, with step "model curve"
    and the fit in evidence["curve"].
    """
    if not subject.year:
        return None, "subject_year_unknown"
    if not mileage:
        return None, "subject_mileage_unknown"
    if not subject.make or not subject.model:
        return None, "subject_model_unknown"
    if not subject.fuel:
        return None, "subject_fuel_unknown"
    pool, ignored = curve_pool(subject, candidates, self_item_number=self_item_number, self_url=self_url)
    if len(pool) < CURVE_MIN_POINTS:
        return None, f"too_few_cars:{len(pool)}"
    years = sorted({c.year for c in pool})
    if len(years) < CURVE_MIN_YEARS:
        return None, f"too_few_years:{len(years)}"
    if not years[0] <= subject.year <= years[-1]:
        return None, f"year_outside_range:{years[0]}-{years[-1]}"
    miles = [c.mileage for c in pool]
    if not min(miles) <= mileage <= max(miles):
        return None, f"mileage_outside_range:{min(miles)}-{max(miles)}"
    fit = fit_curve([(subject.year - c.year, c.mileage, c.price_pence) for c in pool])
    if fit is None:
        return None, "singular_fit"
    if fit.age_slope > 0:
        return None, f"age_slope_positive:{fit.age_slope:.4f}"
    if fit.mileage_slope > 0:
        return None, f"mileage_slope_positive:{fit.mileage_slope:.4f}"
    if fit.rmse > CURVE_MAX_RMSE:
        return None, f"rmse_too_high:{fit.rmse:.3f}"

    ln_ask = fit.predict_ln(0, mileage)
    asking = int(round(math.exp(ln_ask)))
    low_ask = int(round(math.exp(ln_ask - fit.rmse)))
    high_ask = int(round(math.exp(ln_ask + fit.rmse)))
    ebay = [c for c in pool if _origin(c) == "ebay"]
    used = sorted(pool, key=lambda c: (c.price_pence, _url_key(c)))
    source = "combined" if ebay and len(ebay) < len(pool) else "ebay_asking" if ebay else "linkup_asking"
    curve = {
        "cars": fit.n,
        "years": [years[0], years[-1]],
        "mileage": [min(miles), max(miles)],
        "age_slope": round(fit.age_slope, 6),
        "mileage_slope": round(fit.mileage_slope, 6),
        "rmse": round(fit.rmse, 6),
        "predicted_asking_pence": asking,
        # Plain-English helpers: % lower asking price per year older / per 10,000 more miles
        "pct_per_year": round((1 - math.exp(fit.age_slope)) * 100, 1),
        "pct_per_10k_miles": round((1 - math.exp(fit.mileage_slope)) * 100, 1),
    }
    return {
        "median_value_pence": int(round(asking * factor)),
        "low_value_pence": int(round(low_ask * factor)),
        "high_value_pence": int(round(high_ask * factor)),
        "confidence": "medium",
        "comp_count": fit.n,
        "source": source,
        "disagree": False,
        "step": CURVE_STEP,
        "evidence": {
            "used": [c.as_dict() for c in used],
            "ignored": _ignored_text(ignored),
            "median_asking_pence": asking,
            "factor": factor,
            "disagree": False,
            "widening_step": CURVE_STEP,
            "curve": curve,
        },
    }, None


def apply_model_curve(
    result: dict,
    subject: Spec,
    mileage: int | None,
    candidates: list[tuple[Comparable, str | None, str | None]],
    *,
    self_item_number: str | None,
    self_url: str | None,
    factor: float,
    key: str = "",
    extra_evidence: dict | None = None,
) -> dict:
    """
    `result` (value_from_snapshot's) unless the equivalent is thin (fewer than MIN_MATCHED
    cars used) and the model curve passes every guard. A rejection is logged
    `[VALUATION] curve rejected key=… reason=…` and `result` is returned unchanged.
    """
    if result.get("comp_count", 0) >= MIN_MATCHED:
        return result
    curve, reason = value_from_curve(subject, mileage, candidates, self_item_number=self_item_number,
                                     self_url=self_url, factor=factor)
    if curve is None:
        logger.info("[VALUATION] curve rejected key=%s reason=%s", key, reason)
        return result
    curve["evidence"].update({k: v for k, v in (extra_evidence or {}).items() if k != "widening_step"})
    c = curve["evidence"]["curve"]
    logger.info(
        "[VALUATION] curve used key=%s cars=%d years=%d-%d miles=%d-%d rmse=%.3f asking=£%d value=£%d",
        key, c["cars"], c["years"][0], c["years"][1], c["mileage"][0], c["mileage"][1], c["rmse"],
        c["predicted_asking_pence"] // 100, curve["median_value_pence"] // 100,
    )
    return curve
