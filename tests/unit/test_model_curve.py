"""
test_model_curve.py

Unit tests for TASK_042 W1's last widening step — the model-level age/mileage curve:
OLS correctness, every guard, no extrapolation, pence rounding, and value selection
(a thin equivalent is valued by curve, a rich one never is).

Run from backend/ directory:
    python -m pytest ../tests/unit/test_model_curve.py -v
"""
import logging
import math
import os
import random
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "../../backend"))

from app.services.comparables import Comparable, value_from_snapshot
from app.services.equivalents import spec_of
from app.services.model_curve import (
    CURVE_STEP,
    apply_model_curve,
    curve_pool,
    fit_curve,
    value_from_curve,
)

FACTOR = 0.90
SUBJECT = spec_of({"make": "BMW", "model": "1 Series", "year": 2015, "engine_cc": 1995, "fuel_type": "Diesel",
                   "transmission": "Manual"}, "2015 BMW 1 Series 120d")
YEARS = range(2012, 2019)   # F20 years: a 2010 E87 is a different generation and never on the curve
SELF_URL = "https://www.ebay.co.uk/itm/999000999"


def true_price(year: int, mileage: int, base: float = 900_000, age_slope=-0.08, mil_slope=-0.05) -> int:
    age = SUBJECT.year - year
    return int(round(base * math.exp(age_slope * age + mil_slope * mileage / 10_000)))


def car(i, year, mileage, price=None, *, fuel="diesel", engine=1995, perf=False, title=None,
        url=None, make="BMW", model="1 Series"):
    """`perf` is a stored flag the curve must ignore (identities are re-decoded from the title)."""
    c = Comparable(title=title or f"BMW 1 Series 120d {year} FSH", url=url or f"https://www.ebay.co.uk/itm/{1000 + i}",
                   price_pence=price if price is not None else true_price(year, mileage), source="ebay.co.uk",
                   year=year, mileage=mileage, engine_cc=engine, fuel=fuel, performance=perf, origin="ebay")
    return (c, make, model)


def grid(n=14, years=YEARS, **kw):
    """Cars spread over years and mileages (mileage not a function of age)."""
    out = []
    years = list(years)
    for i in range(n):
        y = years[i % len(years)]
        m = 40_000 + ((i * 37) % 11) * 9_000
        out.append(car(i, y, m, **kw))
    return out


def value(cands, mileage=70_000, subject=SUBJECT):
    return value_from_curve(subject, mileage, cands, self_item_number="999000999", self_url=SELF_URL, factor=FACTOR)


# ---------- fit ----------

def test_fit_recovers_known_coefficients():
    pts = [(SUBJECT.year - c.year, c.mileage, c.price_pence) for c, _mk, _md in grid(20)]
    fit = fit_curve(pts)
    assert fit is not None
    assert abs(fit.age_slope - (-0.08)) < 1e-4
    assert abs(fit.mileage_slope - (-0.05)) < 1e-4
    assert abs(fit.intercept - math.log(900_000)) < 1e-4
    assert fit.rmse < 1e-4
    assert fit.n == 20


def test_fit_singular_when_mileage_tracks_age():
    pts = [(a, 10_000 * a + 20_000, 500_000 - 10_000 * a) for a in range(10)]
    assert fit_curve(pts) is None
    assert fit_curve([(1, 50_000, 400_000)] * 3) is None


def test_curve_value_and_pence_rounding():
    result, reason = value(grid(14), mileage=70_000)
    assert reason is None
    asking = 900_000 * math.exp(-0.05 * 7)
    ev = result["evidence"]
    assert abs(ev["median_asking_pence"] - asking) <= 2
    for k in ("median_value_pence", "low_value_pence", "high_value_pence", "median_asking_pence"):
        v = result[k] if k in result else ev[k]
        assert isinstance(v, int)
    assert result["median_value_pence"] == int(round(ev["median_asking_pence"] * FACTOR))
    assert result["low_value_pence"] <= result["median_value_pence"] <= result["high_value_pence"]
    assert result["confidence"] == "medium"
    assert result["step"] == CURVE_STEP and ev["widening_step"] == CURVE_STEP
    assert ev["curve"]["cars"] == 14 == len(ev["used"]) == result["comp_count"]
    assert ev["curve"]["years"] == [2012, 2018]
    assert ev["curve"]["pct_per_year"] == 7.7      # 1 − e^−0.08
    assert ev["curve"]["pct_per_10k_miles"] == 4.9  # 1 − e^−0.05
    assert [c["price_pence"] for c in ev["used"]] == sorted(c["price_pence"] for c in ev["used"])


def test_curve_is_deterministic_whatever_the_order():
    cands = grid(14)
    shuffled = cands[:]
    random.Random(4).shuffle(shuffled)
    assert value(cands)[0] == value(shuffled)[0]


# ---------- pool ----------

def test_pool_filters_spec_self_spares_duplicates_and_years():
    good = grid(10)
    bad = [
        car(100, 2015, 60_000, fuel="petrol", title="BMW 1 Series 118i 2015"),
        car(101, 2015, 60_000, title="BMW M135i 2015", engine=2979, fuel="petrol"),
        car(102, 2015, 60_000, perf=False, title="BMW 1 Series M140i 2015"),
        car(103, 2015, 60_000, engine=3000),
        car(104, 2015, 60_000, title="BMW 320d 2015", model="3 Series"),
        car(105, 2015, 60_000, title="Audi A3 2.0 TDI 2015", make="Audi", model="A3"),
        car(106, 2015, 60_000, url=SELF_URL),
        car(107, 2015, 60_000, title="BMW 120d spares or repair"),
        car(108, 2008, 60_000),
        car(109, 2015, None, price=600_000),
        car(110, 2010, 60_000, title="BMW 1 Series 120d E87 2010"),
        (good[0][0], "BMW", "1 Series"),
    ]
    pool, ignored = curve_pool(SUBJECT, good + bad, self_item_number="999000999", self_url=SELF_URL)
    assert len(pool) == 10
    assert ignored == {"spec": 2, "version": 2, "model": 2, "generation": 1, "self": 1, "not_roadworthy": 1,
                       "mismatch": 2, "duplicate": 1}


def test_pool_engine_within_20pct_and_unknown_engine_kept():
    cands = [car(1, 2015, 60_000, engine=2300), car(2, 2015, 60_000, engine=None, title="BMW 1 Series 2015")]
    pool, _ = curve_pool(SUBJECT, cands, self_item_number=None, self_url=None)
    assert len(pool) == 2


def test_pool_trusts_titles_not_stored_flags():
    """A stored 'not performance' flag on a Golf-R-style title never gets it on the curve."""
    cands = [car(1, 2015, 60_000, perf=False, title="BMW M135i 2015", fuel="petrol", engine=2979)]
    pool, ignored = curve_pool(SUBJECT, cands, self_item_number=None, self_url=None)
    assert pool == [] and ignored == {"version": 1}


# ---------- guards ----------

def test_guard_too_few_cars():
    assert value(grid(9))[1] == "too_few_cars:9"


def test_guard_too_few_years():
    assert value(grid(14, years=[2014, 2015]))[1] == "too_few_years:2"


def test_guard_no_year_extrapolation():
    # Subject 2018 → pool 2012–2016: 2018 is newer than any car seen
    newer = spec_of({"make": "BMW", "year": 2018, "fuel_type": "Diesel"}, "2018 BMW 1 Series 120d")
    _, reason = value(grid(20, years=range(2012, 2017)), subject=newer)
    assert reason.startswith("year_outside_range")


def test_guard_no_mileage_extrapolation():
    assert value(grid(14), mileage=200_000)[1].startswith("mileage_outside_range")
    assert value(grid(14), mileage=10_000)[1].startswith("mileage_outside_range")


def test_guard_positive_age_slope():
    cands = grid(14)
    for c, _mk, _md in cands:
        c.price_pence = true_price(c.year, c.mileage, age_slope=0.06)
    assert value(cands)[1].startswith("age_slope_positive")


def test_guard_positive_mileage_slope():
    cands = grid(14)
    for c, _mk, _md in cands:
        c.price_pence = true_price(c.year, c.mileage, mil_slope=0.04)
    assert value(cands)[1].startswith("mileage_slope_positive")


def test_guard_spread_too_wide():
    cands = grid(14)
    for i, (c, _mk, _md) in enumerate(cands):
        c.price_pence = int(c.price_pence * (1.5 if i % 2 else 0.6))
    assert value(cands)[1].startswith("rmse_too_high")


def test_guard_singular_fit():
    cands = [car(i, 2012 + i % 7, 20_000 + 10_000 * (i % 7)) for i in range(14)]
    assert value(cands, mileage=50_000)[1] == "singular_fit"


def test_guard_subject_facts_needed():
    assert value(grid(14), mileage=None)[1] == "subject_mileage_unknown"
    from dataclasses import replace
    assert value(grid(14), subject=replace(SUBJECT, year=None))[1] == "subject_year_unknown"
    assert value(grid(14), subject=replace(SUBJECT, fuel=None))[1] == "subject_fuel_unknown"


# ---------- value selection ----------

def snapshot_of(n, year=2015, mileage=70_000):
    return [Comparable(title=f"BMW 1 Series 120d {year} #{i}", url=f"https://www.ebay.co.uk/itm/snap{i}",
                       price_pence=650_000 + i * 1000, source="ebay.co.uk", year=year,
                       mileage=mileage + i * 1000, engine_cc=1995, fuel="diesel", variant="120d",
                       origin="ebay").as_dict() for i in range(n)]


def select(snapshot, cands, mileage=70_000):
    base = value_from_snapshot(snapshot, {}, subject=SUBJECT, mileage=mileage, self_item_number="999000999",
                               self_url=SELF_URL, factor=FACTOR, max_n=12, make_hint="BMW",
                               extra_evidence={"equivalent_key": "k", "from_index": True})
    snap_cands = [(Comparable.from_dict(d), "BMW", "1 Series") for d in snapshot]
    return base, apply_model_curve(base, SUBJECT, mileage, snap_cands + cands, self_item_number="999000999",
                                   self_url=SELF_URL, factor=FACTOR, key="k",
                                   extra_evidence={"equivalent_key": "k", "from_index": True})


def test_thin_equivalent_valued_by_curve():
    base, result = select(snapshot_of(2), grid(12))
    assert base["comp_count"] == 2
    assert result["step"] == CURVE_STEP
    assert result["comp_count"] == 14          # 2 snapshot cars + 12 others
    assert result["confidence"] == "medium"
    assert result["evidence"]["equivalent_key"] == "k" and result["evidence"]["from_index"] is True
    assert result["evidence"]["widening_step"] == CURVE_STEP


def test_rich_equivalent_never_uses_curve():
    base, result = select(snapshot_of(8), grid(14))
    assert result is base
    assert result["step"] == "close"            # trim unknown on both: close at best
    assert "curve" not in result["evidence"]


def test_rejected_curve_leaves_thin_value_and_logs(caplog):
    with caplog.at_level(logging.INFO, logger="app.services.model_curve"):
        base, result = select(snapshot_of(2), grid(5))
    assert result is base
    assert "curve rejected key=k reason=too_few_cars:7" in caplog.text
