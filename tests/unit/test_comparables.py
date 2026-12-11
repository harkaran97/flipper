"""
test_comparables.py

Unit tests for TASK_041 — cleaning comparables (self, spares, identity match,
duplicates, mileage, outliers), parsing raw LinkUp results and combining one honest
valuation with its evidence.

Run from backend/ directory:
    python -m pytest ../tests/unit/test_comparables.py -v
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "../../backend"))

from app.adapters.linkup.search import build_comparables_query, mileage_band
from app.services.equivalents import spec_of
from app.services.comparables import (
    Comparable,
    combine_valuation,
    match_comparables,
    select_tier,
    item_number,
    parse_linkup_results,
    source_label,
)


def c(title, price, url, year=None, mileage=None, source="ebay.co.uk"):
    return Comparable(title=title, price_pence=price, url=url, source=source, year=year, mileage=mileage)


SELF_ID = "v1|336925176163|0"
SELF_URL = "https://www.ebay.co.uk/itm/336925176163"


def test_item_number():
    assert item_number(SELF_ID) == "336925176163"
    assert item_number("ebay_stub_002") == "ebay_stub_002"
    assert item_number(None) is None


def test_clean_drops_self_spares_other_cars_duplicates_mileage_and_outliers():
    subject = spec_of({"make": "Nissan", "model": "Juke", "year": 2018}, "2018 Nissan Juke 1.6 Tekna")
    comps = [
        c("2018 Nissan Juke 1.6 Tekna", 850000, "https://www.ebay.co.uk/itm/1", 2018, 60000),
        c("2018 Nissan Juke 1.6 Tekna", 820000, "https://www.ebay.co.uk/itm/2", 2018, 55000),
        c("2018 Juke spares or repair", 300000, "https://www.ebay.co.uk/itm/3"),
        c("Juke non runner", 250000, "https://www.ebay.co.uk/itm/4"),
        c("2018 Juke this car", 250000, SELF_URL + "?hash=x"),
        c("2010 Nissan Qashqai 1.6", 600000, "https://www.ebay.co.uk/itm/5", 2010),
        c("2018 Nissan Juke 1.6 Tekna", 500000, "https://www.ebay.co.uk/itm/6", 2018, 140000),
        c("2018 Nissan Juke 1.6 Tekna", 850000, "https://www.ebay.co.uk/itm/1?x=1", 2018),
        c("2018 Nissan Juke 1.6 Tekna", 3_000_000, "https://www.ebay.co.uk/itm/7", 2018, 61000),
        c("2018 Nissan Juke 1.6 Tekna", 900000, "https://www.ebay.co.uk/itm/8", 2018, 62000),
        c("2018 Nissan Juke 1.6 Tekna", 870000, "https://www.ebay.co.uk/itm/9", 2018, 58000),
        c("2018 Nissan Juke 1.6 Tekna", 860000, "https://www.ebay.co.uk/itm/10", 2018, 59000),
    ]
    kept, ignored, rejected = match_comparables(comps, subject, self_item_number=item_number(SELF_ID),
                                                self_url=SELF_URL, make_hint="Nissan")
    assert ignored == {"self": 1, "not_roadworthy": 2, "model": 1, "duplicate": 1}
    assert [r[0].url for r in rejected] == ["https://www.ebay.co.uk/itm/5"]
    tier, used, sel_ignored = select_tier(kept, 60000, max_n=12)
    assert tier == "exact"
    assert sorted(x.url for x in used) == sorted(f"https://www.ebay.co.uk/itm/{i}" for i in (1, 2, 8, 9, 10))
    assert sel_ignored == {"mismatch": 1, "outlier": 1}


def test_parse_linkup_keeps_single_price_skips_list_and_priceless():
    results = [
        {"name": "2018 Nissan Juke Tekna", "url": "https://www.autotrader.co.uk/car-details/1",
         "content": "2018 Nissan Juke Tekna, 61,000 miles, FSH. £8,495"},
        {"name": "Used Nissan Juke for sale", "url": "https://www.autotrader.co.uk/cars/list",
         "content": "Juke from £2,995 ... Juke £5,495"},
        {"name": "Nissan Juke review", "url": "https://example.com/review", "content": "A good car."},
        {"name": "Ford Focus 2018", "url": "https://www.gumtree.com/p/x", "content": "Focus £4,000"},
    ]
    comps = parse_linkup_results(results, "Juke")
    assert len(comps) == 1
    assert comps[0].price_pence == 849500
    assert comps[0].year == 2018 and comps[0].mileage == 61000
    assert comps[0].source == "autotrader.co.uk"


def test_combine_values_pool_times_factor_with_evidence():
    ebay = [c(f"car {i}", p, f"https://www.ebay.co.uk/itm/{i}") for i, p in enumerate([800000, 850000, 900000])]
    linkup = [c("lu", 860000, "https://www.autotrader.co.uk/1", source="autotrader.co.uk")]
    r = combine_valuation(ebay, linkup, {"self": 1, "not_roadworthy": 2}, 0.90)
    assert r["evidence"]["median_asking_pence"] == 855000
    assert r["median_value_pence"] == round(855000 * 0.90)
    assert r["comp_count"] == 4 and r["confidence"] == "medium" and r["source"] == "combined"
    assert [u["price_pence"] for u in r["evidence"]["used"]] == [800000, 850000, 860000, 900000]
    assert r["evidence"]["used"][2]["source_label"] == "AutoTrader"
    assert r["evidence"]["ignored"] == {"was this car": 1, "spares, repair or damaged": 2}
    assert r["evidence"]["factor"] == 0.90


def test_combine_confidence_levels_and_disagreement_downgrade():
    many = [c("e", 800000 + i, f"https://www.ebay.co.uk/itm/{i}") for i in range(8)]
    assert combine_valuation(many, [], {}, 0.9)["confidence"] == "high"
    assert combine_valuation(many[:2], [], {}, 0.9)["confidence"] == "low"
    ebay = [c("e", p, f"https://www.ebay.co.uk/itm/{p}") for p in (500000, 510000, 520000, 530000, 540000)]
    linkup = [c("l", p, f"https://www.gumtree.com/{p}", source="gumtree.com") for p in (800000, 810000, 820000)]
    r = combine_valuation(ebay, linkup, {}, 0.9)
    # 8 comparables would be "high"; eBay and LinkUp medians differ by > 30% → one level lower
    assert r["disagree"] is True
    assert r["confidence"] == "medium"
    assert r["evidence"]["disagree"] is True
    agree = [c("l", p, f"https://www.gumtree.com/{p}", source="gumtree.com") for p in (515000, 525000, 535000)]
    r2 = combine_valuation(ebay, agree, {}, 0.9)
    assert r2["disagree"] is False and r2["confidence"] == "high"


def test_combine_nothing_usable():
    r = combine_valuation([], [], {"outlier": 2}, 0.9)
    assert r["median_value_pence"] == 0 and r["confidence"] == "low" and r["comp_count"] == 0


def test_linkup_query_is_facts_only():
    q = build_comparables_query("Nissan", "Juke", 2018, "Tekna", "Petrol", 1197, 58400)
    assert q == "2018 Nissan Juke Tekna 1.2L petrol for sale UK 60,000 miles"
    assert "median" not in q.lower() and "return" not in q.lower()
    assert mileage_band(None) is None and mileage_band(4000) == 10000


def test_source_labels():
    assert source_label("autotrader.co.uk") == "AutoTrader"
    assert source_label("ebay.co.uk") == "eBay"
    assert source_label("dealer-example.co.uk") == "dealer-example.co.uk"
