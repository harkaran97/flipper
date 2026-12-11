"""
test_equivalents.py

Unit tests for TASK_042 W1 on the vehicle identity engine — Spec from decode()
(performance flag, variant, specifics), the v3 equivalent key, spec lines, match tiers
replacing the old year/engine widening, nearest-mileage pick, valuing from a
valuation_index snapshot (re-decoded every time) and the valuator's index handling.

Run from backend/ directory:
    python -m pytest ../tests/unit/test_equivalents.py -v
"""
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "../../backend"))

from app.services.comparables import (
    IGNORED_LABELS,
    Comparable,
    clean_for_index,
    match_comparables,
    nearest_mileage,
    parse_linkup_results,
    reason_category,
    value_from_snapshot,
)
from app.services.equivalents import (
    Spec,
    display_names,
    engine_litres,
    equivalent_key,
    spec_line,
    spec_of,
    spec_of_vehicle,
)


# ── Performance flag (hot / super cars) ───────────────────────────────────────

@pytest.mark.parametrize("make,text", [
    ("BMW", "BMW 1M Coupe"),
    ("BMW", "BMW 1 Series M135i 5dr"),
    ("BMW", "M140i Shadow Edition"),
    ("BMW", "BMW M3 Competition"),
    ("BMW", "X5 M50d"),
    ("Audi", "Audi S3 2.0 TFSI quattro"),
    ("Audi", "Audi RS 3 Sportback"),
    ("Audi", "Audi RS6 Avant"),
    ("Mercedes-Benz", "Mercedes C63 AMG"),
    ("Mercedes-Benz", "Mercedes-Benz A45 4Matic"),
    ("Ford", "Ford Focus ST-3"),
    ("Ford", "Ford Fiesta ST 200"),
    ("Ford", "Ford Focus RS"),
    ("Volkswagen", "VW Golf GTI Performance"),
    ("VW", "Volkswagen Golf R 2.0 TSI 4Motion"),
    ("Honda", "Honda Civic Type R GT"),
    ("Vauxhall", "Vauxhall Corsa VXR"),
    ("Seat", "SEAT Leon Cupra 280"),
    ("Renault", "Renault Clio RS 200"),
    ("Renault", "Renaultsport Megane 250"),
    ("Peugeot", "Peugeot 208 GTi"),
    ("Mini", "MINI John Cooper Works"),
    ("Mini", "MINI Cooper S 3dr"),
])
def test_performance_cars_are_flagged(make, text):
    s = spec_of({"make": make}, text)
    assert s.performance is True and s.perf_badge


@pytest.mark.parametrize("make,text", [
    ("BMW", "BMW 120d M Sport 5dr"),          # M Sport is a trim, not an M car
    ("BMW", "BMW 320d M Sport"),
    ("BMW", "BMW 1 Series 118i SE"),
    ("Audi", "Audi A3 2.0 TDI S line"),        # S line is a trim
    ("Mercedes-Benz", "Mercedes C220d AMG Line"),  # AMG Line is a trim
    ("Ford", "Ford Fiesta 1.0 EcoBoost ST-Line"),  # ST-Line is not an ST
    ("Ford", "Ford Focus 1.6 Zetec"),
    ("Volkswagen", "VW Golf 1.6 TDI R-Line"),  # R-Line is not an R
    ("Volkswagen", "Volkswagen Golf R Line 1.5 TSI"),
    ("Volkswagen", "VW Golf GT 2.0 TDI"),      # GT is a warm trim
    ("Renault", "Renault Clio RS Line"),
    ("Seat", "SEAT Leon FR 2.0 TDI"),
    ("Mini", "MINI Cooper SD"),                # diesel, not a Cooper S
    ("Mini", "MINI Cooper"),
    ("Hyundai", "Hyundai i30 N Line"),
    ("Peugeot", "Peugeot 208 GT Line"),
    ("Honda", "Honda Civic 1.8 i-VTEC SE"),
])
def test_badge_borrowing_trims_are_not_performance(make, text):
    s = spec_of({"make": make}, text)
    assert s.performance is False and s.perf_badge is None


def test_gtd_is_its_own_model_but_not_hot():
    s = spec_of({"make": "VW"}, "VW Golf GTD 2.0 TDI")
    assert s.perf_badge == "gtd" and s.performance is False and s.variant == "GTD"


# ── Variant (display only), specifics ─────────────────────────────────────────

@pytest.mark.parametrize("make,text,variant", [
    ("BMW", "BMW 120d M Sport", "120d"),
    ("BMW", "2015 BMW 320d SE", "320d"),
    ("BMW", "BMW M135i", "M135i"),
    ("BMW", "BMW 330e M Sport", "330e"),
    ("Volkswagen", "VW Golf 1.6 TDI SE", "TDI"),
    ("Volkswagen", "VW Golf GTI", "GTI"),
    ("Mercedes-Benz", "Mercedes C 220 d Sport", "C220d"),
    ("Ford", "Ford Focus Zetec", None),
])
def test_variant(make, text, variant):
    assert spec_of({"make": make}, text).variant == variant


def test_spec_of_ebay_item_specifics():
    aspects = [
        {"name": "Make", "value": "BMW"}, {"name": "Model", "value": "1 Series"},
        {"name": "Engine Size", "value": "1995 cc"}, {"name": "Fuel Type", "value": "Diesel"},
        {"name": "Transmission", "value": "Manual"}, {"name": "Year", "value": "2012"},
    ]
    s = spec_of(aspects, "BMW 1 Series 120d M Sport 5dr")
    assert (s.make, s.model, s.generation, s.trim, s.engine_cc, s.fuel, s.transmission, s.year) == \
        ("bmw", "1-series", "f20", "m-sport", 1995, "diesel", "manual", 2012)
    assert s.variant == "120d" and s.performance is False and s.identity is not None


def test_spec_of_vehicle_uses_fields_as_specifics_and_hints():
    from types import SimpleNamespace
    v = SimpleNamespace(make="Volkswagen", model="Golf", year=2010, engine_cc=1968, fuel_type="Diesel",
                        transmission="Manual", trim=None)
    s = spec_of_vehicle(v, "2010 VW Golf GT TDI 5dr")
    assert (s.make, s.model, s.trim, s.engine_cc, s.fuel, s.transmission, s.year) == \
        ("volkswagen", "golf", "gt", 1968, "diesel", "manual", 2010)


def test_spec_of_title_only_with_make_hint():
    s = spec_of({}, "2016 VW Golf 1.6 TDI Match manual", make_hint="Volkswagen")
    assert s.make == "volkswagen" and s.engine_cc == 1600 and s.fuel == "diesel"
    assert s.transmission == "manual" and s.year == 2016 and s.trim == "match"


def test_as_dict_has_no_identity_object():
    d = spec_of({}, "2016 VW Golf GTI", make_hint="VW").as_dict()
    assert "identity" not in d and d["perf_badge"] == "gti"


# ── Equivalent key + display ──────────────────────────────────────────────────

def test_equivalent_key_is_v3_identity_key_plus_year():
    s = spec_of({"make": "BMW", "Fuel Type": "Diesel", "Transmission": "Manual", "Year": "2013"},
                "BMW 118d M Sport")
    assert equivalent_key(s) == "v3|bmw|1-series|f20|t4|2.0|diesel|manual|2013"
    # A 1M and a 120d are never the same equivalent; neither are a Golf R and an R-Line
    one_m = spec_of({"make": "BMW", "year": 2012}, "BMW 1M Coupe")
    one_twenty = spec_of({"make": "BMW", "year": 2012}, "BMW 120d M Sport")
    assert equivalent_key(one_m) != equivalent_key(one_twenty)
    r = spec_of({"make": "VW", "year": 2016}, "VW Golf R 2.0 TSI")
    r_line = spec_of({"make": "VW", "year": 2016}, "VW Golf R-Line 2.0 TSI")
    assert equivalent_key(r) != equivalent_key(r_line)
    # A Spec built by hand still keys
    assert equivalent_key(Spec(make="ford", model="focus", year=2018)) == "v3|ford|focus|?|?|?|?|?|2018"


def test_display_names():
    from app.services.vehicle_identity import decode
    assert display_names(decode("2010 VW Golf GT 2.0 TDI mk6")) == ("Mk6", "GT")
    assert display_names(decode("2009 VW Golf GT")) == ("Mk5/Mk6", "GT")
    assert display_names(None) == (None, None)


def test_spec_line():
    assert spec_line("TDI", 1968, "diesel", "manual", 2010, 78000, generation="Mk6", trim="GT") == \
        "Mk6 · GT · 2.0 diesel · manual · 2010 · 78,000 miles"
    assert spec_line("120d", 1995, "diesel", "manual", 2012, 78000, generation="F20", trim="M Sport") == \
        "F20 · M Sport · 120d · 2.0 diesel · manual · 2012 · 78,000 miles"
    assert spec_line("120d", 1995, "diesel", "manual", 2012, 78000) == \
        "120d · 2.0 diesel · manual · 2012 · 78,000 miles"
    assert spec_line(None, None, "petrol", None, 2018, None) == "petrol · 2018"
    assert engine_litres(1995) == "2.0" and engine_litres(None) is None


# ── Matching tiers replace year / engine widening ─────────────────────────────

SUBJECT = spec_of({"make": "BMW", "model": "1 Series", "year": 2013, "fuel_type": "Diesel",
                   "transmission": "Manual"}, "2013 BMW 118d M Sport")


def comp(n, price, title="BMW 118d M Sport", year=2013, mileage=None, **kw):
    return Comparable(title=title, price_pence=price, url=f"https://www.ebay.co.uk/itm/{n}",
                      source="ebay.co.uk", year=year, mileage=mileage, origin="ebay", **kw)


def test_reason_categories():
    assert reason_category("performance model m135i ≠ none") == "version"
    assert reason_category("comparable is a hot car, subject is not") == "version"
    assert reason_category("subject is a r, comparable trim unknown") == "version"
    assert reason_category("generation e87 ≠ f20") == "generation"
    assert reason_category("reject: trim se vs m-sport") == "trim"
    assert reason_category("loose: warm trim gtd ≠ gt") == "trim"
    assert reason_category("year 2009 vs 2013") == "mismatch"
    assert reason_category("engine 1496cc vs 1995cc") == "spec"
    assert reason_category("fuel petrol ≠ diesel") == "spec"
    assert reason_category("model 3-series ≠ 1-series") == "model"
    assert reason_category("close: trim unknown") == "unclear"
    assert set(IGNORED_LABELS) >= {"version", "generation", "trim", "spec", "model", "unclear"}


def test_match_rejects_performance_models_and_other_engines():
    comps = [
        comp(1, 900000), comp(2, 920000, "BMW 120d M Sport 5dr"),
        comp(3, 1500000, "BMW M135i"), comp(4, 2400000, "BMW 1M Coupe", year=2012),
        comp(5, 700000, "BMW 116d ES"), comp(6, 850000, "BMW 118d SE"),
        comp(7, 900000, "BMW 118d M Sport", year=2008),
    ]
    kept, ignored, _rej = match_comparables(comps, SUBJECT, self_item_number=None, self_url=None, make_hint="BMW")
    # a 120d (190ps) is not the same car as a 118d (150ps): same size, different engine → loose
    assert [(c.url[-1], c.tier) for c in kept] == [("1", "exact"), ("2", "loose"), ("6", "loose")]
    assert ignored == {"version": 2, "spec": 1, "generation": 1}
    assert kept[0].generation == "F20" and kept[0].trim == "M Sport"


def _value(snapshot, mileage, ignored=None, **kw):
    return value_from_snapshot(snapshot, ignored or {}, subject=SUBJECT, mileage=mileage, self_item_number=None,
                               self_url=None, factor=0.9, max_n=12, make_hint="BMW", **kw)


def test_widening_exact_then_close_then_loose():
    exact = [comp(i, 900000 + i * 1000, mileage=80000) for i in range(5)]
    r = _value([c.as_dict() for c in exact], 80000)
    assert r["step"] == "exact" and r["evidence"]["widening_step"] == "exact" and r["comp_count"] == 5

    close = [comp(10 + i, 880000 + i * 1000, year=2015, mileage=80000) for i in range(3)]   # 2 years apart
    r = _value([c.as_dict() for c in exact[:2] + close], 80000)
    assert r["step"] == "close" and r["comp_count"] == 5

    loose = [comp(20 + i, 800000 + i * 1000, "BMW 118d SE", mileage=80000) for i in range(3)]
    r = _value([c.as_dict() for c in exact[:2] + loose], 80000)
    assert r["step"] == "loose" and r["comp_count"] == 5

    # Enough exact: the looser cars are ignored with their reason
    r = _value([c.as_dict() for c in exact + loose], 80000)
    assert r["step"] == "exact" and r["evidence"]["ignored"] == {"a different trim level": 3}


def test_widening_never_lets_a_performance_car_or_other_fuel_in():
    snap = [comp(i, 900000, mileage=80000).as_dict() for i in range(2)]
    snap += [comp(5, 1600000, "BMW M135i", mileage=80000).as_dict(),
             comp(6, 900000, "BMW 118i M Sport petrol", mileage=80000).as_dict()]
    r = _value(snap, 80000)
    assert r["comp_count"] == 2 and r["step"] == "loose"
    assert r["evidence"]["ignored"] == {"a different version (GTI, R…)": 1, "a different engine or fuel": 1}


def test_stored_flags_are_never_trusted():
    """A Golf R stored with performance=False / variant='GT' is still a Golf R when re-decoded."""
    golf_gt = spec_of({"make": "Volkswagen", "model": "Golf", "year": 2010}, "2010 VW Golf GT 2.0 TDI mk6")
    stored = Comparable(title="Volkswagen Golf R MK6 RTech Stage 2+", price_pence=1500000,
                        url="https://www.ebay.co.uk/itm/77", source="ebay.co.uk", year=2010,
                        variant="GT", performance=False, tier="exact").as_dict()
    r = value_from_snapshot([stored], {}, subject=golf_gt, mileage=None, self_item_number=None, self_url=None,
                            factor=0.9, max_n=12, make_hint="Volkswagen")
    assert r["comp_count"] == 0 and r["evidence"]["ignored"] == {"a different version (GTI, R…)": 1}


# ── Nearest mileage + valuing from the index snapshot ─────────────────────────

def test_nearest_mileage():
    comps = [comp(i, 600000, mileage=m) for i, m in enumerate([60000, 75000, 80000, 82000, 150000])]
    comps.append(comp(9, 600000, mileage=None))
    kept, ignored = nearest_mileage(comps, 80000, max_n=3)
    assert [c.mileage for c in kept] == [80000, 82000, 75000]
    assert ignored == {"mismatch": 1, "farther": 2}
    kept, ignored = nearest_mileage(comps, None, max_n=3)
    assert len(kept) == 6 and ignored == {}


def test_value_from_snapshot_no_calls_needed():
    snapshot = [comp(i, p, mileage=m).as_dict() for i, (p, m) in
                enumerate([(500000, 70000), (520000, 75000), (540000, 80000), (900000, 160000)])]
    snapshot.append(Comparable(title="2013 BMW 118d M Sport", price_pence=530000, url="https://www.gumtree.com/x",
                               source="gumtree.com", mileage=78000, origin="linkup").as_dict())
    snapshot.append(comp(99, 510000, mileage=79000).as_dict())   # the car itself
    r = value_from_snapshot(snapshot, {"version": 2}, subject=SUBJECT, mileage=78000, self_item_number="99",
                            self_url=None, factor=0.9, max_n=12, make_hint="BMW")
    assert r["comp_count"] == 4
    assert r["evidence"]["median_asking_pence"] == 525000
    assert r["median_value_pence"] == round(525000 * 0.9)
    assert r["source"] == "combined"
    assert r["evidence"]["ignored"] == {"a different version (GTI, R…)": 2, "was this car": 1,
                                        "a different year or mileage": 1}
    assert r["evidence"]["price_basis"] == "asking"


def test_outlier_band_is_tight():
    snap = [comp(i, p, mileage=80000).as_dict() for i, p in enumerate(
        [600000, 610000, 620000, 630000, 640000, 350000, 1050000])]
    r = _value(snap, 80000)
    assert r["comp_count"] == 5 and r["evidence"]["ignored"] == {"an unusual price": 2}


def test_comparable_from_old_snapshot_dict():
    old = {"title": "2018 Juke", "price_pence": 800000, "url": "u", "source": "ebay.co.uk",
           "year": 2018, "mileage": 60000, "source_label": "eBay", "step": "year ±2"}
    c = Comparable.from_dict(old)
    assert c.engine_cc is None and c.performance is False and c.origin is None and c.tier is None


def test_index_pool_and_hit_rebuild_value_identically():
    import json
    comps = [comp(i, 600000 + i * 7000, year=2012 + (i % 3), mileage=50000 + i * 9000) for i in range(9)]
    pool = clean_for_index(comps, [], subject=SUBJECT, self_item_number=None, self_url=None, make_hint="BMW")
    assert len(pool["comps"]) == 9 and pool["step"] == "exact"
    snapshot = [c.as_dict() for c in pool["comps"]]
    stored = json.loads(json.dumps(snapshot))
    for miles in (None, 50000, 90000, 140000):
        a, b = _value(snapshot, miles), _value(stored, miles)
        assert (a["median_value_pence"], a["comp_count"], a["step"]) == \
            (b["median_value_pence"], b["comp_count"], b["step"])


def test_tier_is_chosen_after_the_mileage_filter():
    exact_high = [comp(i, 600000 + i * 1000, mileage=150000) for i in range(5)]
    close_low = [comp(10 + i, 650000 + i * 1000, year=2015, mileage=80000) for i in range(5)]
    snapshot = [c.as_dict() for c in exact_high + close_low]
    r = _value(snapshot, 80000)
    assert r["step"] == "close" and r["comp_count"] == 5
    r = _value(snapshot, 150000)
    assert r["step"] == "exact" and r["comp_count"] == 5


# ── LinkUp snippets carry spec ────────────────────────────────────────────────

def test_parse_linkup_reads_spec_from_snippet():
    results = [
        {"name": "2013 BMW 1 Series 118d M Sport", "url": "https://www.autotrader.co.uk/car-details/1",
         "content": "2.0 diesel, manual, 78,000 miles. £6,495"},
        {"name": "2013 BMW 1 Series M135i", "url": "https://www.autotrader.co.uk/car-details/2",
         "content": "3.0 petrol, 40,000 miles. £14,995"},
    ]
    comps = parse_linkup_results(results, "1 Series", make="BMW")
    assert len(comps) == 2
    first, m135 = comps
    assert (first.engine_cc, first.fuel, first.transmission, first.origin) == (1995, "diesel", "manual", "linkup")
    kept, ignored, _rej = match_comparables(comps, SUBJECT, self_item_number=None, self_url=None, make_hint="BMW")
    assert kept == [first] and ignored == {"version": 1}


# ── API: the evidence snapshot carries identity, spec line and price basis ────

def test_valuation_breakdown_spec_line_and_sentence():
    from app.api.opportunities import _valuation_breakdown
    c = comp(1, 650000, "2013 BMW 118d M Sport", mileage=78000, fuel="diesel", transmission="manual")
    from app.services.comparables import identify
    identify(c, "BMW")
    v = _valuation_breakdown({"used": [c.as_dict()], "median_asking_pence": 650000, "factor": 0.9,
                              "ignored": {}, "widening_step": "close"})
    car = v.used[0]
    assert car.spec_line == "F20 · M Sport · 118d · 2.0 diesel · manual · 2013 · 78,000 miles"
    assert (car.generation, car.trim) == ("F20", "M Sport")
    assert v.widening_step == "close" and v.price_basis == "asking"
    assert v.price_sentence == ("Cars usually sell for about 10% less than they're advertised for, "
                                "so we expect about £5,850.")
    sold = _valuation_breakdown({"used": [c.as_dict()], "median_asking_pence": 650000, "factor": 0.9,
                                 "price_basis": "sold", "sold_count": 6, "median_value_pence": 612300})
    assert "10% less" not in sold.price_sentence and "6 cars like this sold" in sold.price_sentence
    mixed = _valuation_breakdown({"used": [c.as_dict()], "median_asking_pence": 650000, "factor": 0.9,
                                  "price_basis": "mixed", "sold_count": 2, "asking_count": 4,
                                  "median_value_pence": 600000})
    assert mixed.price_sentence == ("We combined 2 recent sales and 4 cars still for sale, counting real "
                                    "sales most, so we expect about £6,000.")
    # Evidence stored before TASK_042 still reads
    old = _valuation_breakdown({"used": [{"title": "t", "price_pence": 1, "year": 2012, "mileage": None,
                                          "source_label": "eBay", "url": "u"}], "median_asking_pence": 1})
    assert old.used[0].spec_line == "2012" and old.widening_step is None


# ── market_valuator: thin rows, failed eBay searches, savepoints, search words ─

class _FakeSavepoint:
    def __init__(self, log):
        self.log = log

    async def __aenter__(self):
        self.log.append("savepoint")
        return self

    async def __aexit__(self, exc_type, exc, tb):
        self.log.append("rollback" if exc_type else "release")
        return False


class _FakeSession:
    """Records statements; `row` is what a SELECT returns; `fail` makes execute raise."""

    def __init__(self, row=None, fail=False):
        self.row, self.fail, self.log, self.statements = row, fail, [], []

    def begin_nested(self):
        return _FakeSavepoint(self.log)

    async def execute(self, stmt):
        self.statements.append(stmt)
        if self.fail:
            raise RuntimeError("db error")
        row = self.row

        class _Result:
            def scalar_one_or_none(self):
                return row
        return _Result()


def _index_row(comp_count, days_old=1):
    from datetime import datetime, timedelta
    from types import SimpleNamespace
    return SimpleNamespace(comp_count=comp_count, refreshed_at=datetime.utcnow() - timedelta(days=days_old))


@pytest.mark.asyncio
async def test_thin_index_row_is_not_a_hit():
    from app.services import market_valuator as mv
    assert await mv._fresh_index_row(_FakeSession(row=_index_row(5)), "k") is not None
    assert await mv._fresh_index_row(_FakeSession(row=_index_row(4)), "k") is None
    assert await mv._fresh_index_row(_FakeSession(row=_index_row(0)), "k") is None
    assert await mv._fresh_index_row(_FakeSession(row=_index_row(12, days_old=31)), "k") is None


@pytest.mark.asyncio
async def test_index_lookup_failure_rolls_back_a_savepoint_only():
    from app.services import market_valuator as mv
    session = _FakeSession(fail=True)
    assert await mv._fresh_index_row(session, "k") is None
    assert session.log == ["savepoint", "rollback"]


def _vehicle():
    import uuid
    from types import SimpleNamespace
    return SimpleNamespace(make="BMW", model="1 Series", year=2013, trim=None, fuel_type="diesel",
                           engine_cc=1995, mileage=80000, listing_id=uuid.uuid4())


async def _rebuild(monkeypatch, session, ebay_raises):
    from app.services import market_valuator as mv

    class _Adapter:
        async def search_sold(self, *a):
            if ebay_raises:
                raise RuntimeError("eBay down")
            return []

    async def _no_details(*a, **k):
        return set()

    async def _linkup(*a, **k):
        return [comp(i, 600000) for i in range(6)]

    async def _no_upsert(*a, **k):
        return None

    monkeypatch.setattr(mv, "get_sold_adapter", lambda: _Adapter())
    monkeypatch.setattr(mv, "_add_vehicle_details", _no_details)
    monkeypatch.setattr(mv, "_linkup_comparables", _linkup)
    monkeypatch.setattr(mv, "_upsert_comparables", _no_upsert)
    return await mv._rebuild_index(session, "k", SUBJECT, None, _vehicle())


def _index_writes(session):
    return [s for s in session.statements if "valuation_index" in str(s)]


@pytest.mark.asyncio
async def test_failed_ebay_search_does_not_write_the_index(monkeypatch):
    session = _FakeSession()
    snapshot, _ignored, step, _now = await _rebuild(monkeypatch, session, ebay_raises=True)
    assert len(snapshot) == 6 and step == "exact"     # this car is still valued from LinkUp
    assert _index_writes(session) == []

    session = _FakeSession()
    await _rebuild(monkeypatch, session, ebay_raises=False)
    assert len(_index_writes(session)) == 1


@pytest.mark.asyncio
async def test_index_upsert_failure_is_contained_in_a_savepoint(monkeypatch):
    session = _FakeSession(fail=True)
    snapshot, *_ = await _rebuild(monkeypatch, session, ebay_raises=False)
    assert len(snapshot) == 6
    # comparable_listings upsert (stubbed, succeeds) + index upsert (fails, rolled back)
    assert session.log == ["savepoint", "release", "savepoint", "rollback"]


def test_search_keywords_for_performance_models_only():
    from app.services.market_valuator import search_keywords
    assert search_keywords(spec_of({"make": "VW"}, "2016 VW Golf R"), "Golf") == "Golf R"
    assert search_keywords(spec_of({"make": "BMW"}, "2014 BMW M135i"), "1 Series") == "1 Series M135i"
    assert search_keywords(spec_of({"make": "VW"}, "2009 VW Golf GT"), "Golf") is None
    assert search_keywords(SUBJECT, "1 Series") is None


@pytest.mark.asyncio
async def test_search_passes_keywords_only_to_adapters_that_take_them():
    from app.services.market_valuator import _search_ebay
    calls = []

    class _Old:
        async def search_sold(self, make, model, year):
            calls.append(("old", make, model, year))
            return []

    class _New:
        supports_keywords = True

        async def search_sold(self, make, model, year, keywords=None):
            calls.append(("new", keywords))
            return []

    await _search_ebay(_Old(), "VW", "Golf", 2016, "Golf R")
    await _search_ebay(_New(), "VW", "Golf", 2016, "Golf R")
    assert calls == [("old", "VW", "Golf", 2016), ("new", "Golf R")]
