"""
test_whole_vehicle_filter.py

Unit tests for TASK_040 — parts listings and out-of-band prices never reach the
pipeline.

Run from backend/ directory:
    python -m pytest ../tests/unit/test_whole_vehicle_filter.py -v
"""
import asyncio
import os
import sys
from unittest.mock import AsyncMock, patch

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "../../backend"))

from app.adapters.base import RawListing
from app.adapters.ebay.listings import EbayListingsAdapter, has_vehicle_aspects
from app.workers import ingestion_worker


def test_no_year_or_mileage_is_not_a_whole_vehicle():
    assert has_vehicle_aspects([]) is False
    assert has_vehicle_aspects([{"name": "Brand", "value": "BMW"}]) is False
    assert has_vehicle_aspects([{"name": "Year", "value": ""}]) is False


def test_year_or_mileage_is_a_whole_vehicle():
    assert has_vehicle_aspects([{"name": "Year", "value": "2015"}]) is True
    assert has_vehicle_aspects([{"name": "Registration Year", "value": "2015"}]) is True
    assert has_vehicle_aspects([{"name": "Mileage", "value": "84,000"}]) is True


class _OneListingAdapter:
    def __init__(self, listing):
        self._listing = listing

    async def search_listings(self, query, filters):
        return [self._listing]


def test_listing_below_price_band_is_dropped_without_touching_the_db():
    wing = RawListing(
        external_id="wing", source="ebay", title="vw golf r mk7.5 wing",
        description="", price_pence=15000, postcode="LE1", url="https://x", raw_json={},
    )
    with patch.object(ingestion_worker.settings, "min_price_pence", 100000):
        # session=None: any DB access would raise, proving the drop happens first
        stats = asyncio.run(ingestion_worker.run_poll_cycle(None, _OneListingAdapter(wing), None))
    assert stats["out_of_price_band"] == 1
    assert stats["passed"] == 0


def test_search_sends_price_currency():
    adapter = EbayListingsAdapter()
    adapter._client.get = AsyncMock(return_value={"itemSummaries": []})
    asyncio.run(adapter.search_listings(query="", filters={}))
    params = adapter._client.get.call_args.args[1]
    assert "priceCurrency:GBP" in params["filter"]
    assert "price:[" in params["filter"]
    assert "buyingOptions:{FIXED_PRICE|AUCTION|CLASSIFIED_AD}" in params["filter"]


def test_search_runs_each_phrase_and_dedupes_by_item_id():
    from app.adapters.ebay.listings import SEARCH_PHRASES

    def summary(item_id):
        return {"itemId": item_id, "title": f"car {item_id}", "price": {"value": "2000"},
                "itemWebUrl": f"https://www.ebay.co.uk/itm/{item_id}", "itemLocation": {"postalCode": "LE1"}}

    calls = []

    async def fake_get(path, params):
        calls.append(params["q"])
        # every phrase returns item A; the second phrase also returns B
        items = [summary("A")] + ([summary("B")] if len(calls) == 2 else [])
        return {"itemSummaries": items}

    adapter = EbayListingsAdapter()
    adapter._client.get = fake_get
    listings = asyncio.run(adapter.search_listings(query="", filters={}))
    assert calls == SEARCH_PHRASES
    assert [x.external_id for x in listings] == ["A", "B"]


def test_linkup_raw_search_uses_cheapest_tier():
    from app.adapters.linkup import search as ls

    captured = {}

    class FakeClient:
        def search(self, **kwargs):
            captured.update(kwargs)
            return {"results": [{"name": "n", "url": "https://u", "content": "c"}]}

    with patch.object(ls, "get_client", lambda: FakeClient()):
        results = asyncio.run(ls.search_comparables_raw("2018 Nissan Juke for sale UK"))
    assert captured["depth"] == "flash"
    assert captured["output_type"] == "searchResults"
    assert captured["max_results"] == 20
    assert "structured_output_schema" not in captured
    assert results == [{"name": "n", "url": "https://u", "content": "c"}]


def test_comparables_search_structured_first_then_text_without_year():
    from app.adapters.ebay.sold import EbaySoldAdapter

    calls = []

    async def fake_get(path, params):
        calls.append(params)
        if "aspect_filter" in params:
            return {"itemSummaries": []}          # e.g. messy model name → no structured match
        return {"itemSummaries": [{"itemId": "v1|9|0", "title": "2017 Ford Focus Titanium",
                                   "price": {"value": "5995"}, "itemWebUrl": "https://www.ebay.co.uk/itm/9"}]}

    adapter = EbaySoldAdapter()
    adapter._client.get = fake_get
    comps = asyncio.run(adapter.search_sold("Ford", "Focus", 2018))
    assert calls[0]["aspect_filter"] == "categoryId:9801,Make:{Ford},Model:{Focus}"
    assert calls[0]["limit"] == "200"
    assert calls[1]["q"] == "Ford Focus" and "2018" not in calls[1]["q"]
    assert comps[0].year == 2017 and comps[0].item_id == "v1|9|0" and comps[0].sold_price_pence == 599500


def test_every_search_phrase_passes_the_prefilter():
    from app.adapters.ebay.listings import SEARCH_PHRASES
    from app.services.listing_prefilter import should_process_listing
    for phrase in SEARCH_PHRASES:
        assert should_process_listing(f"2015 BMW 320d {phrase}", ""), phrase
