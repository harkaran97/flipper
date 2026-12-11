"""
test_identity_valuation.py

Regression tests for valuing on the vehicle identity engine: the user's 2009 Golf GT
card (valued against Golf Rs, R32s, GTIs, Mk4 V5/V6s and Mk7 GTDs), the same trap in
other families (118d M Sport vs M135i/M140i/1M, Fiesta Zetec S vs ST, Civic Type S vs
Type R, A3 S line vs S3/RS3, Corsa SRi vs VXR), sold-price evidence pooled with asking
prices, and the model curve refusing other versions.

Run from backend/ directory:
    python -m pytest ../tests/unit/test_identity_valuation.py -v
"""
import os
import sys
from dataclasses import replace
from types import SimpleNamespace

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "../../backend"))

from app.adapters.ebay.insights import SoldObservation
from app.services.comparables import Comparable, clean_for_index, value_from_snapshot
from app.services.equivalents import equivalent_key, spec_of, spec_of_vehicle
from app.services.model_curve import curve_pool

FACTOR = 0.90

GOLF_CARD_TITLES = [
    "VW GOLF GTIMK6 2.0 TSI DSG", "VW Golf GTI MK5", "Genuine Mk4 Golf 4Motion 2.8 V6 Petrol Manual",
    "vw golf mk4 v5 2.3", "VW GOLF MK7 2.0GTD DSG AUTO HPI CLEAR NEW TURBO DRIVES MINT FULL MOT",
    "Volkswagen Golf GTI Pirelli edition", "Volkswagen Golf Mk7 GTD Automatic Ulez Free Euro 6",
    "Mk5 Golf Gti Edition 30 Sliver", "VW GOLF GTI PERFORMANCE EDITION", "Mk6 Volkswagen Golf R Dsg",
    "Volkswagen Golf R MK6 RTech Stage 2+", "VOLKSWAGEN GOLF GTD DSG", "Volkswagen Golf Gti Performance Pack",
    "Mk5 Golf R32 DSG 3Door", "Volkswagen Golf R 4motion Panoramic Roof",
    "VW GOLF GTI DSG Performance Pack FSH HPI Clear 2.0 TSI MK7", "Vw Golf R32", "Volkswagen Golf GTI ED35",
    "VW Golf GTD Mk7.5", "Vw golf gti", "Volkswagen Golf R 7.5",
]
GOLF_GTS = [
    ("2009 VW Golf GT 2.0 TDI 140 5dr", 2009, 138000, 325000),
    ("2010 Volkswagen Golf GT TDI 140 mk6", 2010, 129000, 360000),
    ("2008 VW Golf 2.0 TDI GT Sport 5 door", 2008, 151000, 280000),
    ("2009 Golf GT 2.0 TDI DSG", 2009, 160000, 300000),
    ("VW GOLF GT TDI 2009 FSH", 2009, 147000, 310000),
    ("2010 VW Golf GT 2.0 TDI 140 mk6 6 speed manual", 2010, 121000, 345000),
]
GOLF_STD = [
    ("2009 VW Golf Match 1.6 TDI", 2009, 140000, 240000),
    ("2010 Golf SE 1.6 TDI Bluemotion", 2010, 135000, 255000),
    ("2009 Volkswagen Golf SE 1.9 TDI", 2009, 150000, 230000),
]


def _comp(i, title, price, year=None, mileage=None):
    return Comparable(title=title, price_pence=price, url=f"https://www.ebay.co.uk/itm/{1000 + i}",
                      source="ebay.co.uk", year=year, mileage=mileage, origin="ebay")


def _card_comps():
    """The 21 cars from the original card, priced like the card (all far above a GT)."""
    return [_comp(i, t, 900000 + i * 25000) for i, t in enumerate(GOLF_CARD_TITLES)]


def _golf_subject():
    vehicle = SimpleNamespace(make="Volkswagen", model="Golf", year=2009, engine_cc=None, fuel_type=None,
                              transmission=None, trim=None)
    return spec_of_vehicle(vehicle, "2009 Volkswagen Golf GT")


def _value(subject, comps, mileage, make, **kw):
    pool = clean_for_index(comps, [], subject=subject, self_item_number=None, self_url=None, make_hint=make)
    return pool, value_from_snapshot([c.as_dict() for c in pool["comps"]], pool["ignored"], subject=subject,
                                     mileage=mileage, self_item_number=None, self_url=None, factor=FACTOR,
                                     max_n=12, make_hint=make, **kw)


# ── The user's Golf GT ────────────────────────────────────────────────────────

def test_golf_gt_subject_identity():
    s = _golf_subject()
    assert (s.make, s.model, s.trim, s.perf_badge, s.performance) == ("volkswagen", "golf", "gt", None, False)
    assert s.identity.generation_candidates == ("mk5", "mk6")
    assert equivalent_key(s).startswith("v3|volkswagen|golf|?|w3-gt|")


def test_golf_gt_card_comparables_are_all_rejected():
    _pool, r = _value(_golf_subject(), _card_comps(), 143208, "Volkswagen")
    assert r["comp_count"] == 0 and r["evidence"]["used"] == []
    assert r["evidence"]["ignored"] == {"a different version (GTI, R…)": 21}


def test_golf_gt_valued_from_gts_only():
    comps = _card_comps() + [_comp(100 + i, *row[:1], row[3], row[1], row[2]) for i, row in enumerate(GOLF_GTS)]
    comps += [_comp(200 + i, row[0], row[3], row[1], row[2]) for i, row in enumerate(GOLF_STD)]
    _pool, r = _value(_golf_subject(), comps, 143208, "Volkswagen")
    used = r["evidence"]["used"]
    assert {u["title"] for u in used} == {row[0] for row in GOLF_GTS}
    assert all(u["trim"] == "GT" for u in used)
    assert r["step"] == "close"          # the subject's generation is ambiguous (Mk5/Mk6): close at best
    ignored = r["evidence"]["ignored"]
    assert ignored["a different version (GTI, R…)"] == 21
    assert ignored["a different trim level"] == 3        # SE / Match: loose, not needed
    assert r["median_value_pence"] == round(317500 * FACTOR)


def test_thin_golf_gt_widens_to_se_and_match():
    comps = _card_comps() + [_comp(100 + i, row[0], row[3], row[1], row[2]) for i, row in enumerate(GOLF_GTS[:2])]
    comps += [_comp(200 + i, row[0], row[3], row[1], row[2]) for i, row in enumerate(GOLF_STD)]
    _pool, r = _value(_golf_subject(), comps, 143208, "Volkswagen")
    titles = {u["title"] for u in r["evidence"]["used"]}
    assert titles == {GOLF_GTS[0][0], GOLF_GTS[1][0]} | {row[0] for row in GOLF_STD}
    assert r["step"] == "loose"
    assert not any("GTI" in t.upper() or " R" in t for t in titles)


# ── The same trap in other families ───────────────────────────────────────────

FAMILIES = [
    ("BMW", "1 Series", 2013, "2013 BMW 118d M Sport",
     ["2013 BMW M135i", "2016 BMW M140i Shadow", "2011 BMW 1M Coupe", "BMW M135I 5DR AUTO 2014"],
     ["2013 BMW 118d M Sport 5dr", "2014 BMW 118d M Sport", "2013 BMW 1 Series 118d M Sport 3dr",
      "2012 BMW 118d M Sport manual", "2013 BMW 118D MSPORT"]),
    ("Ford", "Fiesta", 2015, "2015 Ford Fiesta Zetec S 1.0 EcoBoost",
     ["2015 Ford Fiesta ST-2", "2016 Ford Fiesta ST 200", "2014 FORD FIESTA ST3 1.6"],
     ["2015 Ford Fiesta Zetec S 1.0 Ecoboost 140", "2016 Fiesta Zetec S 1.0 EcoBoost",
      "2014 Ford Fiesta 1.0 Zetec S 3dr", "2015 FORD FIESTA ZETEC S ECOBOOST", "2015 Fiesta Zetec-S 1.0T"]),
    ("Honda", "Civic", 2008, "2008 Honda Civic Type S 1.8 i-VTEC",
     ["2008 Honda Civic Type R GT", "2009 Civic Type R FN2", "Honda Civic Type-R 2007"],
     ["2008 Honda Civic Type S GT 1.8", "2007 Civic 1.8 Type S", "2009 Honda Civic 1.8 i-VTEC Type S",
      "2008 HONDA CIVIC TYPE S 1.8", "2008 Civic Type-S 1.8 3dr"]),
    ("Audi", "A3", 2015, "2015 Audi A3 2.0 TDI S line",
     ["2015 Audi S3 2.0 TFSI quattro", "2016 Audi RS3 Sportback", "AUDI S3 SPORTBACK 2015"],
     ["2015 Audi A3 2.0 TDI S Line Sportback", "2014 A3 2.0 TDI S line 150", "2016 Audi A3 2.0 TDI S line",
      "2015 AUDI A3 SLINE 2.0 TDI", "2015 Audi A3 Sportback 2.0 TDI S-Line"]),
    ("Vauxhall", "Corsa", 2012, "2012 Vauxhall Corsa SRi 1.4",
     ["2012 Vauxhall Corsa VXR", "2013 Corsa VXR Nurburgring", "VAUXHALL CORSA 1.6T VXR 2011"],
     ["2012 Vauxhall Corsa 1.4 SRi 3dr", "2013 Corsa SRi 1.4 VX-Line", "2011 Vauxhall Corsa SRi 1.4",
      "2012 CORSA SRI 1.4 16V", "2012 Vauxhall Corsa 1.4i SRi"]),
]


@pytest.mark.parametrize("make,model,year,subject_title,performance,same", FAMILIES,
                         ids=[f[3] for f in FAMILIES])
def test_ordinary_trim_never_valued_against_its_performance_model(make, model, year, subject_title,
                                                                  performance, same):
    subject = spec_of({"make": make, "model": model, "year": year}, subject_title, make_hint=make)
    comps = [_comp(i, t, 2_000_000 + i * 50_000, mileage=60000) for i, t in enumerate(performance)]
    comps += [_comp(100 + i, t, 800_000 + i * 10_000, mileage=60000) for i, t in enumerate(same)]
    _pool, r = _value(subject, comps, 60000, make)
    assert {u["title"] for u in r["evidence"]["used"]} == set(same)
    assert r["evidence"]["ignored"]["a different version (GTI, R…)"] == len(performance)


def test_performance_subject_only_uses_its_own_model():
    subject = spec_of({"make": "Volkswagen", "model": "Golf", "year": 2016}, "2016 VW Golf R 2.0 TSI 4Motion DSG")
    comps = [_comp(i, t, 2_000_000, year=2016, mileage=50000) for i, t in enumerate(
        ["2016 VW Golf R 4Motion DSG", "Volkswagen Golf R 2016 300ps", "2016 GOLF R DSG 5DR",
         "2015 VW Golf R 2.0 TSI", "2017 Volkswagen Golf R"])]
    comps += [_comp(50 + i, t, 1_500_000, year=2016, mileage=50000) for i, t in enumerate(
        ["2016 VW Golf GTI Performance", "2016 Golf R-Line 2.0 TDI", "2016 VW Golf GTD", "2016 VW Golf 2.0"])]
    _pool, r = _value(subject, comps, 50000, "Volkswagen")
    assert {u["title"] for u in r["evidence"]["used"]} == {c.title for c in comps[:5]}


# ── Sold evidence ─────────────────────────────────────────────────────────────

def _sold(i, title, price, end_reason="sold", year=2009, mileage=140000):
    return SoldObservation(title=title, url=f"https://www.ebay.co.uk/itm/9{i:04d}", source="ebay_insights",
                           end_reason=end_reason, sold_price_pence=price if end_reason == "sold" else None,
                           last_asking_pence=price if end_reason != "sold" else None, year=year, mileage=mileage)


def _gt_comps():
    return [_comp(100 + i, row[0], row[3], row[1], row[2]) for i, row in enumerate(GOLF_GTS)]


def test_no_sold_evidence_keeps_asking_basis():
    _pool, r = _value(_golf_subject(), _gt_comps(), 143208, "Volkswagen", sold=[], min_sold=5)
    assert r["evidence"]["price_basis"] == "asking"
    assert r["median_value_pence"] == round(r["evidence"]["median_asking_pence"] * FACTOR)


def test_sold_basis_from_matched_sales_only():
    sold = [_sold(i, f"2009 VW Golf GT 2.0 TDI #{i}", 300000 + i * 2000) for i in range(6)]
    sold += [_sold(10, "2009 VW Golf R32 DSG", 900000), _sold(11, "Mk6 Golf GTI DSG", 800000, year=2010),
             _sold(12, "2009 Golf GT 2.0 TDI", 290000, mileage=40000)]
    _pool, r = _value(_golf_subject(), _gt_comps(), 143208, "Volkswagen", sold=sold, min_sold=5,
                      delisted_factor=0.95)
    ev = r["evidence"]
    assert ev["price_basis"] == "sold" and ev["sold_count"] == 6
    assert r["median_value_pence"] == 305000          # weighted median of the six GT sales
    assert {u["end_reason"] for u in ev["used"]} == {"sold"} and len(ev["used"]) == 6
    assert ev["sold_ignored"] == {"a different version (GTI, R…)": 2, "a different year or mileage": 1}
    assert r["source"] == "ebay_sold"


def test_mixed_basis_pools_sold_and_asking():
    sold = [_sold(1, "2009 VW Golf GT 2.0 TDI", 300000),
            _sold(2, "2010 Golf GT TDI mk6", 310000, end_reason="ended_probably_sold", year=2010)]
    _pool, r = _value(_golf_subject(), _gt_comps(), 143208, "Volkswagen", sold=sold, min_sold=5,
                      delisted_factor=0.95)
    ev = r["evidence"]
    assert ev["price_basis"] == "mixed"
    assert (ev["sold_count"], ev["probably_sold_count"], ev["asking_count"]) == (1, 1, 6)
    assert r["comp_count"] == 8 and r["source"] == "sold_and_asking"


def test_price_sentence_follows_the_basis():
    from app.api.opportunities import price_sentence
    asking = price_sentence({"price_basis": "asking", "factor": 0.9, "median_value_pence": 285750})
    assert "10% less than they're advertised" in asking and "£2,858" in asking
    sold = price_sentence({"price_basis": "sold", "sold_count": 6, "median_value_pence": 305000, "factor": 0.9})
    assert "advertised" not in sold and "£3,050" in sold
    assert price_sentence({"widening_step": "model curve", "factor": 0.9, "median_value_pence": 1}) is None


# ── Model curve ───────────────────────────────────────────────────────────────

def test_curve_pool_keeps_the_same_version_across_years_only():
    subject = replace(_golf_subject(), fuel="diesel", engine_cc=1968)
    cands = []
    for i, (title, year) in enumerate([
        ("VW Golf GT 2.0 TDI mk6", 2010), ("VW Golf GT 2.0 TDI mk5", 2006), ("VW Golf GT 2.0 TDI", 2008),
        ("VW Golf R mk6", 2011), ("VW Golf GTD mk6", 2011), ("VW Golf GTI mk5", 2007),
        ("VW Golf GT TDI mk7", 2014),
    ]):
        c = Comparable(title=title, price_pence=300000, url=f"https://www.ebay.co.uk/itm/5{i}", source="ebay.co.uk",
                       year=year, mileage=120000, fuel="diesel" if "TDI" in title else None)
        cands.append((c, "Volkswagen", "Golf"))
    pool, ignored = curve_pool(subject, cands, self_item_number=None, self_url=None)
    assert sorted(c.title for c in pool) == ["VW Golf GT 2.0 TDI", "VW Golf GT 2.0 TDI mk5", "VW Golf GT 2.0 TDI mk6"]
    assert ignored["version"] == 3 and ignored["generation"] == 1


# ── Scheduling ────────────────────────────────────────────────────────────────

def test_sold_tracker_runs_daily_before_the_poll():
    from datetime import datetime, timezone
    from main import next_sold_tracker_run
    assert next_sold_tracker_run(datetime(2026, 12, 31, 7, tzinfo=timezone.utc)) == \
        datetime(2027, 1, 1, 6, tzinfo=timezone.utc)
    assert next_sold_tracker_run(datetime(2026, 3, 1, 5, tzinfo=timezone.utc)) == \
        datetime(2026, 3, 1, 6, tzinfo=timezone.utc)
