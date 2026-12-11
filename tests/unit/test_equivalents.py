"""
test_equivalents.py

Unit tests for TASK_042 W1 — equivalents (spec parsing, performance flag, equivalent
key), spec matching of comparables, widening, nearest-mileage pick and valuing from a
valuation_index snapshot.

Run from backend/ directory:
    python -m pytest ../tests/unit/test_equivalents.py -v
"""
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "../../backend"))

from app.services.comparables import (
    Comparable,
    clean_comparables,
    clean_with_widening,
    nearest_mileage,
    parse_linkup_results,
    value_from_snapshot,
)
from app.services.equivalents import (
    Spec,
    engine_cc_from_text,
    engine_litres,
    equivalent_key,
    normalise_fuel,
    normalise_model,
    normalise_transmission,
    performance_marker,
    spec_line,
    spec_mismatch,
    spec_of,
)


# ── Performance flag ──────────────────────────────────────────────────────────

@pytest.mark.parametrize("make,text", [
    ("BMW", "BMW 1M Coupe"),
    ("BMW", "BMW 1 Series M135i 5dr"),
    ("BMW", "M140i Shadow Edition"),
    ("BMW", "BMW M3 Competition"),
    ("BMW", "BMW M2"),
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
    ("Mini", "Mini JCW"),
    ("Mini", "MINI Cooper S 3dr"),
])
def test_performance_cars_are_flagged(make, text):
    assert performance_marker(make, text) is not None
    assert spec_of({"make": make}, text).performance is True


@pytest.mark.parametrize("make,text", [
    ("BMW", "BMW 120d M Sport 5dr"),          # M Sport is a trim, not an M car
    ("BMW", "BMW 320d M Sport"),
    ("BMW", "BMW X5 xDrive30d M Sport"),
    ("BMW", "BMW 1 Series 118i SE"),
    ("Audi", "Audi A3 2.0 TDI S line"),        # S line is a trim
    ("Audi", "Audi A4 Avant S-Line"),
    ("Mercedes-Benz", "Mercedes C220d AMG Line"),  # AMG Line is a trim
    ("Mercedes-Benz", "Mercedes A180 AMG Sport"),  # AMG Sport is a trim too
    ("Mercedes-Benz", "Mercedes C200 AMG-Sport Edition"),
    ("Ford", "Ford Fiesta 1.0 EcoBoost ST-Line"),  # ST-Line is not an ST
    ("Ford", "Ford Focus ST Line X"),
    ("Ford", "Ford Focus 1.6 SE"),
    ("Volkswagen", "VW Golf 1.6 TDI R-Line"),  # R-Line is not an R
    ("Volkswagen", "Volkswagen Golf R Line 1.5 TSI"),
    ("Volkswagen", "VW Golf GTD"),
    ("Renault", "Renault Clio RS Line"),
    ("Seat", "SEAT Leon FR 2.0 TDI"),
    ("Mini", "MINI Cooper SD"),                # diesel, not a Cooper S
    ("Mini", "MINI Cooper SE"),                # electric
    ("Mini", "MINI Cooper"),
    ("Hyundai", "Hyundai i30 N Line"),
    ("Peugeot", "Peugeot 208 GT Line"),
    ("Vauxhall", "Vauxhall Corsa SRi VX-Line"),
    ("Honda", "Honda Civic 1.8 i-VTEC SE"),
])
def test_badge_borrowing_trims_are_not_performance(make, text):
    assert performance_marker(make, text) is None
    assert spec_of({"make": make}, text).performance is False


def test_performance_needs_the_make():
    assert performance_marker(None, "S3 ST RS M3") is None
    assert performance_marker("Toyota", "Yaris ST") is None


# ── Variant, engine, fuel, transmission ───────────────────────────────────────

@pytest.mark.parametrize("make,text,variant", [
    ("BMW", "BMW 120d M Sport", "120d"),
    ("BMW", "2015 BMW 320d SE", "320d"),
    ("BMW", "BMW 1 Series 118i", "118i"),
    ("BMW", "BMW M135i", "M135i"),
    ("BMW", "BMW 1M", "1M"),
    ("Volkswagen", "VW Golf 1.6 TDI SE", "TDI"),
    ("Ford", "Ford Focus 1.0 EcoBoost Zetec", "EcoBoost"),
    ("Volkswagen", "VW Golf GTI", "GTI"),
    ("Volkswagen", "Golf GTD 2.0 TDI", "GTD"),
    ("Mercedes-Benz", "Mercedes C 220 d Sport", "C220d"),
    ("Mercedes-Benz", "Mercedes E350 CDI", "E350d"),
    ("Ford", "Ford Focus Zetec", None),
])
def test_variant(make, text, variant):
    assert spec_of({"make": make}, text).variant == variant


def test_engine_from_text():
    assert engine_cc_from_text("Golf 1.6 TDI") == 1600
    assert engine_cc_from_text("2.0L diesel") == 2000
    assert engine_cc_from_text("1998cc") == 1998
    assert engine_cc_from_text("£3,995 1 owner") is None
    assert engine_cc_from_text("Golf mk 7.5 GTI") is None   # a generation, not 7.5 litres
    assert engine_litres(1995) == "2.0" and engine_litres(1598) == "1.6" and engine_litres(None) is None


def test_normalisers():
    assert normalise_fuel("Diesel") == "diesel"
    assert normalise_fuel("Petrol Hybrid") == "hybrid"
    assert normalise_fuel("Electric") == "electric"
    assert normalise_fuel(None) is None
    assert normalise_transmission("Manual") == "manual"
    assert normalise_transmission("Semi-Automatic") == "automatic"
    assert normalise_transmission("7-speed DSG") == "automatic"
    assert normalise_model("BMW", "320d") == "3 series"
    assert normalise_model("BMW", "1 Series") == "1 series"
    assert normalise_model("Mercedes-Benz", "C220") == "c-class"
    assert normalise_model("Volkswagen", "VW Golf") == "golf"
    assert normalise_model("Ford", "Unknown") is None


def test_spec_of_ebay_item_specifics():
    aspects = [
        {"name": "Make", "value": "BMW"}, {"name": "Model", "value": "1 Series"},
        {"name": "Engine Size", "value": "1995 cc"}, {"name": "Fuel Type", "value": "Diesel"},
        {"name": "Transmission", "value": "Manual"}, {"name": "Year", "value": "2012"},
    ]
    s = spec_of(aspects, "BMW 1 Series 120d M Sport 5dr")
    assert s == Spec(make="bmw", model="1 series", variant="120d", engine_cc=1995, fuel="diesel",
                     transmission="manual", year=2012, performance=False)


def test_spec_of_vehicle_fields_and_bmw_code_fuel():
    s = spec_of({"make": "BMW", "model": "320d", "year": 2015, "engine_cc": 1995, "fuel_type": None,
                 "transmission": "manual", "trim": "d"}, "BMW 320d 2015 Spares or Repair")
    assert s.variant == "320d" and s.fuel == "diesel" and s.model == "3 series" and s.year == 2015


def test_spec_of_title_only_with_make_hint():
    s = spec_of({}, "2016 VW Golf 1.6 TDI Match manual", make_hint="Volkswagen")
    assert s.make == "volkswagen" and s.engine_cc == 1600 and s.fuel == "diesel"
    assert s.transmission == "manual" and s.year == 2016 and s.variant == "TDI"


# ── Equivalent key ────────────────────────────────────────────────────────────

def test_equivalent_key():
    s = Spec(make="bmw", model="1 series", variant="120d", engine_cc=1995, fuel="diesel",
             transmission="manual", year=2012)
    assert equivalent_key(s) == "bmw|1 series|120d|2.0|diesel|manual|2012|std"
    assert equivalent_key(Spec(make="ford", model="focus", year=2018)) == "ford|focus|?|?|?|?|2018|std"
    # Engine rounding: 1995 and 1968 cc are both 2.0 L
    assert equivalent_key(Spec(make="vw", engine_cc=1968)) == equivalent_key(Spec(make="vw", engine_cc=1995))
    # A 1M and a 120d are never the same equivalent
    one_m = spec_of({"make": "BMW", "model": "1 Series", "year": 2012}, "BMW 1M Coupe")
    one_twenty = spec_of({"make": "BMW", "model": "1 Series", "year": 2012}, "BMW 120d M Sport")
    assert equivalent_key(one_m) != equivalent_key(one_twenty)


def test_spec_line():
    assert spec_line("120d", 1995, "diesel", "manual", 2012, 78000) == \
        "120d · 2.0 diesel · manual · 2012 · 78,000 miles"
    assert spec_line(None, None, "petrol", None, 2018, None) == "petrol · 2018"


# ── Matching rules ────────────────────────────────────────────────────────────

SUBJECT = Spec(make="bmw", model="1 series", variant="120d", engine_cc=1995, fuel="diesel",
               transmission="manual", year=2012)


def test_spec_mismatch_rules():
    assert not spec_mismatch(SUBJECT, Spec(variant="120d", engine_cc=1995, fuel="diesel"))
    assert not spec_mismatch(SUBJECT, Spec())                                  # unknowns pass
    assert spec_mismatch(SUBJECT, Spec(fuel="petrol"))                         # fuel differs
    assert spec_mismatch(SUBJECT, Spec(engine_cc=2979))                        # engine > ±10%
    assert not spec_mismatch(SUBJECT, Spec(engine_cc=2150))                    # within ±10%
    assert spec_mismatch(SUBJECT, Spec(engine_cc=2350))                        # outside ±10% …
    assert not spec_mismatch(SUBJECT, Spec(engine_cc=2350), engine_tolerance=0.20)  # … inside ±20%
    assert spec_mismatch(SUBJECT, Spec(performance=True))                      # 1M for a 120d
    assert spec_mismatch(SUBJECT, Spec(variant="118d"))                        # variant differs
    assert not spec_mismatch(SUBJECT, Spec(variant="120D"))                    # case-insensitive
    assert not spec_mismatch(None, Spec(performance=True))                     # no subject, no rule
    perf_subject = Spec(make="bmw", variant="M135i", performance=True)
    assert spec_mismatch(perf_subject, Spec(variant=None, performance=False))


def comp(n, price, year=2012, mileage=None, **spec):
    return Comparable(title=f"car {n}", price_pence=price, url=f"https://www.ebay.co.uk/itm/{n}",
                      source="ebay.co.uk", year=year, mileage=mileage, origin="ebay", **spec)


def test_clean_excludes_performance_comparable_for_ordinary_subject():
    comps = [
        comp(1, 600000, variant="120d", engine_cc=1995, fuel="diesel"),
        comp(2, 620000, variant="120d", engine_cc=1995, fuel="diesel"),
        comp(3, 2400000, variant="1M", engine_cc=2979, fuel="petrol", performance=True),
        comp(4, 650000, variant="118d", engine_cc=1995, fuel="diesel"),
        comp(5, 610000),   # nothing known → kept
    ]
    used, ignored = clean_comparables(comps, self_item_number=None, self_url=None, year=2012,
                                      mileage=None, subject=SUBJECT)
    assert [c.url[-1] for c in used] == ["1", "2", "5"]
    assert ignored == {"spec": 2}


def test_widening_steps():
    exact = [comp(i, 600000 + i, year=2012, engine_cc=1995) for i in range(5)]
    r = clean_with_widening(exact, [], subject=SUBJECT, self_item_number=None, self_url=None, year=2012)
    assert r["step"] == "exact" and len(r["ebay"]) == 5

    few = exact[:3] + [comp(10, 610000, year=2014), comp(11, 620000, year=2010)]
    r = clean_with_widening(few, [], subject=SUBJECT, self_item_number=None, self_url=None, year=2012)
    assert r["step"] == "year ±2" and len(r["ebay"]) == 5

    engines = exact[:3] + [comp(20, 610000, engine_cc=2300), comp(21, 620000, engine_cc=1700)]
    r = clean_with_widening(engines, [], subject=SUBJECT, self_item_number=None, self_url=None, year=2012)
    assert r["step"] == "engine ±20%" and len(r["ebay"]) == 5

    # Never enough: the widest step is used and recorded
    r = clean_with_widening(exact[:2], [], subject=SUBJECT, self_item_number=None, self_url=None, year=2012)
    assert r["step"] == "engine ±20%" and len(r["ebay"]) == 2

    # Widening never lets a different fuel or a performance car in
    bad = exact[:2] + [comp(30, 600000, fuel="petrol"), comp(31, 600000, performance=True)]
    r = clean_with_widening(bad, [], subject=SUBJECT, self_item_number=None, self_url=None, year=2012)
    assert len(r["ebay"]) == 2 and r["ignored"]["spec"] == 2


def test_widening_counts_both_sources():
    ebay = [comp(i, 600000, engine_cc=1995) for i in range(3)]
    linkup = [Comparable(title=f"lu {i}", price_pence=600000, url=f"https://www.autotrader.co.uk/{i}",
                         source="autotrader.co.uk", year=2012, origin="linkup") for i in range(2)]
    r = clean_with_widening(ebay, linkup, subject=SUBJECT, self_item_number=None, self_url=None, year=2012)
    assert r["step"] == "exact" and len(r["ebay"]) == 3 and len(r["linkup"]) == 2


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
    snapshot.append(Comparable(title="lu", price_pence=530000, url="https://www.gumtree.com/x",
                               source="gumtree.com", mileage=78000, origin="linkup").as_dict())
    snapshot.append(comp(99, 510000, mileage=79000).as_dict())   # the car itself
    r = value_from_snapshot(snapshot, {"spec": 2}, mileage=78000, self_item_number="99", self_url=None,
                            factor=0.9, max_n=12, extra_evidence={"widening_step": "exact"})
    assert r["comp_count"] == 4
    assert r["evidence"]["median_asking_pence"] == 525000
    assert r["median_value_pence"] == round(525000 * 0.9)
    assert r["source"] == "combined"
    assert r["evidence"]["ignored"] == {"a different engine or version": 2, "was this car": 1,
                                        "a different year or mileage": 1}
    assert r["evidence"]["widening_step"] == "exact"


def test_comparable_from_old_snapshot_dict():
    old = {"title": "2018 Juke", "price_pence": 800000, "url": "u", "source": "ebay.co.uk",
           "year": 2018, "mileage": 60000, "source_label": "eBay"}
    c = Comparable.from_dict(old)
    assert c.engine_cc is None and c.performance is False and c.origin is None


# ── LinkUp snippets carry spec ────────────────────────────────────────────────

def test_parse_linkup_reads_spec_from_snippet():
    results = [
        {"name": "2012 BMW 1 Series 120d M Sport", "url": "https://www.autotrader.co.uk/car-details/1",
         "content": "2.0 diesel, manual, 78,000 miles. £6,495"},
        {"name": "2012 BMW 1M Coupe", "url": "https://www.autotrader.co.uk/car-details/2",
         "content": "3.0 petrol, 40,000 miles. £24,995"},
    ]
    comps = parse_linkup_results(results, "1 Series", make="BMW")
    assert len(comps) == 2
    first, one_m = comps
    assert (first.variant, first.engine_cc, first.fuel, first.transmission, first.performance) == \
        ("120d", 2000, "diesel", "manual", False)
    assert first.origin == "linkup"
    assert (one_m.variant, one_m.engine_cc, one_m.fuel, one_m.performance) == ("1M", 3000, "petrol", True)
    # …and the cleaning drops the 1M for a 120d
    used, ignored = clean_comparables(comps, self_item_number=None, self_url=None, year=2012,
                                      mileage=None, subject=SUBJECT)
    assert used == [first] and ignored == {"spec": 1}


# ── API: the evidence snapshot carries the spec and a spec line ───────────────

def test_valuation_breakdown_spec_line():
    from app.api.opportunities import _valuation_breakdown
    c = comp(1, 650000, mileage=78000, variant="120d", engine_cc=1995, fuel="diesel", transmission="manual")
    v = _valuation_breakdown({"used": [c.as_dict()], "median_asking_pence": 650000, "factor": 0.9,
                              "ignored": {}, "widening_step": "year ±2"})
    car = v.used[0]
    assert car.spec_line == "120d · 2.0 diesel · manual · 2012 · 78,000 miles"
    assert (car.variant, car.engine_cc, car.fuel, car.transmission) == ("120d", 1995, "diesel", "manual")
    assert v.widening_step == "year ±2"
    # Evidence stored before TASK_042 still reads
    old = _valuation_breakdown({"used": [{"title": "t", "price_pence": 1, "year": 2012, "mileage": None,
                                          "source_label": "eBay", "url": "u"}], "median_asking_pence": 1})
    assert old.used[0].spec_line == "2012" and old.widening_step is None


# ── TASK_042 W1 review fixes ──────────────────────────────────────────────────

def test_amg_sport_is_not_performance_but_amg_is():
    assert performance_marker("Mercedes-Benz", "Mercedes A180 AMG Sport") is None
    assert performance_marker("Mercedes-Benz", "Mercedes SLK 55 AMG") is not None
    assert performance_marker("Mercedes-Benz", "Mercedes-AMG GT") == "AMG"


def test_performance_flag_is_part_of_the_key():
    std = Spec(make="volkswagen", model="golf", engine_cc=1984, fuel="petrol", year=2016)
    perf = Spec(make="volkswagen", model="golf", engine_cc=1984, fuel="petrol", year=2016, performance=True)
    assert equivalent_key(std).endswith("|std") and equivalent_key(perf).endswith("|perf")
    assert equivalent_key(std) != equivalent_key(perf)


def test_mk_generation_is_not_engine_size():
    assert engine_cc_from_text("VW Golf Mk3.5 cabriolet") is None
    assert engine_cc_from_text("Ford Focus MK2.5 Zetec") is None
    assert engine_cc_from_text("Golf Mk 4.5 1.9 TDI") == 1900      # first plausible size after the Mk
    assert engine_cc_from_text("Golf Mk4.5 GTI") is None
    assert engine_cc_from_text("Golf 7.5 1.6 TDI") == 1600         # 7.5 is implausible → 1.6
    assert engine_cc_from_text("Mustang 5.0 V8") == 5000


def test_gtd_and_hdi_variants_ignore_word_order():
    assert spec_of({"make": "VW"}, "VW Golf 2.0 TDI GTD 184").variant == "GTD"
    assert spec_of({"make": "VW"}, "VW Golf GTD 2.0 TDI").variant == "GTD"
    assert spec_of({"make": "Peugeot"}, "Peugeot 308 1.6 e-HDi Active").variant == "HDi"
    assert spec_of({"make": "Peugeot"}, "Peugeot 308 1.6 HDi Active").variant == "HDi"
    assert spec_of({"make": "Peugeot"}, "Peugeot 308 1.6 HDi BlueHDi").variant == "BlueHDi"
    assert spec_of({"make": "Peugeot"}, "Peugeot 308 1.6 e-HDi").fuel == "diesel"


def test_thousands_separator_in_cc():
    from app.adapters.ebay.listings import _parse_engine_cc
    assert engine_cc_from_text("1,995 cc") == 1995
    assert engine_cc_from_text("BMW 120d 1,995cc manual") == 1995
    assert spec_of({"make": "BMW", "Engine Size": "1,995 cc"}, "BMW 120d").engine_cc == 1995
    assert _parse_engine_cc("1,995 cc") == 1995
    assert _parse_engine_cc("1998cc") == 1998
    assert _parse_engine_cc("2.0L") == 2000


def test_bmw_hybrid_code_keeps_lowercase_e():
    assert spec_of({"make": "BMW"}, "BMW 330e M Sport").variant == "330e"
    assert spec_of({"make": "BMW"}, "BMW 330e M Sport").fuel == "hybrid"
    assert spec_of({"make": "BMW"}, "BMW M135i").variant == "M135i"


# Mileage-aware widening: the index snapshot carries the widest pool, each car tagged with
# the narrowest step it matches at; the step is chosen per car after its mileage filter.

def _index_pool(comps):
    from app.services.comparables import clean_for_index
    return clean_for_index(comps, [], subject=SUBJECT, self_item_number=None, self_url=None, year=2012)


def _value(snapshot, mileage, **kw):
    return value_from_snapshot(snapshot, {}, mileage=mileage, self_item_number=None, self_url=None,
                               factor=0.9, max_n=12, **kw)


def test_widening_is_chosen_after_the_mileage_filter():
    exact_high_miles = [comp(i, 600000 + i * 1000, year=2012, mileage=150000, engine_cc=1995) for i in range(5)]
    year_off_low_miles = [comp(10 + i, 650000 + i * 1000, year=2014, mileage=80000, engine_cc=1995)
                          for i in range(5)]
    far = [comp(30, 640000, year=2016, engine_cc=1995)]   # outside even year ±2
    pool = _index_pool(exact_high_miles + year_off_low_miles + far)
    assert pool["step"] == "exact"                         # unknown mileage: the exact cars suffice
    assert len(pool["comps"]) == 10
    assert {c.step for c in pool["comps"]} == {"exact", "year ±2"}
    snapshot = [c.as_dict() for c in pool["comps"]]

    # An 80k-mile car: the exact cars are all > 40% away → widens to year ±2
    r = _value(snapshot, 80000)
    assert r["step"] == "year ±2" and r["evidence"]["widening_step"] == "year ±2"
    assert r["comp_count"] == 5
    # A 150k-mile car: the exact cars are enough, the year-off cars are not used
    r = _value(snapshot, 150000)
    assert r["step"] == "exact" and r["comp_count"] == 5
    assert r["evidence"]["ignored"]["a different year or mileage"] == 5
    # Mileage unknown → exact (as the index row records)
    assert _value(snapshot, None)["step"] == "exact"


def test_widening_falls_back_to_widest_when_nothing_is_enough():
    comps = [comp(i, 600000, year=2012, mileage=60000, engine_cc=1995) for i in range(2)]
    comps.append(comp(5, 600000, year=2012, mileage=60000, engine_cc=2300))   # only at engine ±20%
    snapshot = [c.as_dict() for c in _index_pool(comps)["comps"]]
    r = _value(snapshot, 60000)
    assert r["step"] == "engine ±20%" and r["comp_count"] == 3


def test_hit_and_rebuild_value_identically():
    """REBUILD values from the fresh snapshot; HIT from the JSON-stored copy of it."""
    import json
    comps = [comp(i, 600000 + i * 7000, year=2012 + (i % 3) - 1, mileage=50000 + i * 9000, engine_cc=1995)
             for i in range(9)]
    snapshot = [c.as_dict() for c in _index_pool(comps)["comps"]]
    stored = json.loads(json.dumps(snapshot))
    for miles in (None, 50000, 90000, 140000):
        a, b = _value(snapshot, miles), _value(stored, miles)
        assert (a["median_value_pence"], a["comp_count"], a["step"]) == \
            (b["median_value_pence"], b["comp_count"], b["step"])


def test_old_untagged_snapshot_uses_stored_step():
    snapshot = [comp(i, 600000, mileage=80000).as_dict() for i in range(3)]
    for d in snapshot:
        d.pop("step")
    r = _value(snapshot, 80000, stored_step="year ±2")
    assert r["step"] == "year ±2" and r["evidence"]["widening_step"] == "year ±2" and r["comp_count"] == 3


# ── market_valuator: thin rows, failed eBay searches, savepoints ──────────────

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
    return SimpleNamespace(make="BMW", model="1 Series", year=2012, trim=None, fuel_type="diesel",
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
        return [comp(i, 600000, engine_cc=1995) for i in range(6)]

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
