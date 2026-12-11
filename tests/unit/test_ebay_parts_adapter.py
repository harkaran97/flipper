"""
test_ebay_parts_adapter.py

Unit tests for TASK_042 W3: the eBay parts adapter's request shape and its
fallback when eBay rejects the compatibility_filter request.

Run from backend/ directory:
    python -m pytest ../tests/unit/test_ebay_parts_adapter.py -v --asyncio-mode=auto
"""
import logging
import os
import sys
from unittest.mock import patch

import httpx
import pytest

pytestmark = pytest.mark.asyncio

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "../../backend"))

from app.adapters.ebay.client import EbayClient
from app.adapters.parts import ebay as ebay_parts
from app.adapters.parts.ebay import (
    EBAY_PARTS_CATEGORY,
    EbayPartsAdapter,
    build_compatibility_filter,
)
from config import settings

SEARCH_URL = "https://api.ebay.com/buy/browse/v1/item_summary/search"

ITEM = {
    "title": "Engine oil 5W-30 5L",
    "price": {"value": "24.99"},
    "shippingOptions": [{"shippingCost": {"value": "0.00"}}],
    "condition": "NEW",
    "itemWebUrl": "https://www.ebay.co.uk/itm/1",
}


@pytest.fixture(autouse=True)
def live_parts():
    with patch.object(settings, "parts_stub", False), \
         patch.object(settings, "ebay_parts_live", True):
        yield


def _status_error(status: int, params: dict) -> httpx.HTTPStatusError:
    request = httpx.Request("GET", SEARCH_URL, params=params)
    response = httpx.Response(status, request=request, text='{"errors":[{"errorId":12501}]}')
    return httpx.HTTPStatusError(
        f"Client error '{status}'", request=request, response=response
    )


def _fake_get(calls: list, compat_status: int | None = 400, items=None):
    """EbayClient.get stand-in: rejects compatibility calls with compat_status."""
    async def get(self, path, params):
        calls.append(dict(params))
        if "compatibility_filter" in params and compat_status is not None:
            raise _status_error(compat_status, params)
        return {"itemSummaries": list(items if items is not None else [ITEM])}
    return get


# ── request shape ────────────────────────────────────────────────────────────

def test_compatibility_filter_uses_semicolons():
    assert build_compatibility_filter(2014, "BMW", "320d") == "Year:2014;Make:BMW;Model:320d"


def test_compatibility_filter_keeps_spaces_strips_syntax_chars():
    assert (
        build_compatibility_filter(2012, "Land Rover", "Range Rover: Sport;")
        == "Year:2012;Make:Land Rover;Model:Range Rover Sport"
    )


def test_compatibility_params_shape():
    params = EbayPartsAdapter.build_compatibility_params("Engine oil", "BMW", "320d", 2014)
    assert params == {
        "q": "Engine oil",
        "category_ids": EBAY_PARTS_CATEGORY,
        "compatibility_filter": "Year:2014;Make:BMW;Model:320d",
        "filter": "itemLocationCountry:GB,deliveryCountry:GB",
        "sort": "price",
        "limit": "10",
    }
    assert "," not in params["compatibility_filter"]


def test_compatibility_params_url_encoding():
    params = EbayPartsAdapter.build_compatibility_params("Brake pads", "Land Rover", "Discovery", 2010)
    url = str(httpx.Request("GET", SEARCH_URL, params=params).url)
    assert "compatibility_filter=Year%3A2010%3BMake%3ALand%20Rover%3BModel%3ADiscovery" in url


def test_keyword_params_with_and_without_year():
    with_year = EbayPartsAdapter.build_keyword_params("Engine oil", "BMW", "320d", 2014)
    assert with_year["q"] == "Engine oil BMW 320d 2014"
    assert with_year["category_ids"] == EBAY_PARTS_CATEGORY
    assert "compatibility_filter" not in with_year
    assert "GB" in with_year["filter"]
    assert EbayPartsAdapter.build_keyword_params("Engine oil", "BMW", "320d")["q"] == "Engine oil BMW 320d"


# ── live path ────────────────────────────────────────────────────────────────

async def test_compatibility_success_makes_one_call():
    calls: list = []
    with patch.object(EbayClient, "get", new=_fake_get(calls, compat_status=None)):
        results = await EbayPartsAdapter().search("Engine oil", "BMW", "320d", 2014)
    assert len(calls) == 1
    assert calls[0]["compatibility_filter"] == "Year:2014;Make:BMW;Model:320d"
    assert len(results) == 1 and results[0].total_cost_pence == 2499


async def test_400_falls_back_to_vehicle_keyword_query():
    calls: list = []
    with patch.object(EbayClient, "get", new=_fake_get(calls, compat_status=400)):
        results = await EbayPartsAdapter().search("Engine oil", "BMW", "320d", 2014)
    assert len(calls) == 2
    fallback = calls[1]
    assert fallback["q"] == "Engine oil BMW 320d 2014"
    assert fallback["category_ids"] == EBAY_PARTS_CATEGORY
    assert "compatibility_filter" not in fallback
    assert fallback["filter"] == "itemLocationCountry:GB,deliveryCountry:GB"
    assert len(results) == 1 and results[0].supplier == "eBay"


async def test_400_then_empty_vehicle_query_uses_broad_keyword():
    calls: list = []
    responses = iter([[], [ITEM]])

    async def get(self, path, params):
        calls.append(dict(params))
        if "compatibility_filter" in params:
            raise _status_error(400, params)
        return {"itemSummaries": next(responses)}

    with patch.object(EbayClient, "get", new=get):
        results = await EbayPartsAdapter().search("Engine oil", "BMW", "320d", 2014)
    assert [c["q"] for c in calls] == ["Engine oil", "Engine oil BMW 320d 2014", "Engine oil BMW 320d"]
    assert len(results) == 1


async def test_everything_failing_never_fails_the_part():
    async def get(self, path, params):
        raise _status_error(400, params)

    with patch.object(EbayClient, "get", new=get):
        assert await EbayPartsAdapter().search("Engine oil", "BMW", "320d", 2014) == []


async def test_rejection_logged_once_and_compat_skipped_in_window(caplog):
    calls: list = []
    adapter = EbayPartsAdapter()
    parts = ["Engine oil", "Oil filter", "Brake pads", "Clutch kit"]
    with caplog.at_level(logging.WARNING, logger=ebay_parts.__name__), \
         patch.object(EbayClient, "get", new=_fake_get(calls, compat_status=400)):
        for part in parts:
            assert await adapter.search(part, "BMW", "320d", 2014)

    rejections = [r for r in caplog.records if "rejected the compatibility" in r.getMessage()]
    assert len(rejections) == 1
    assert not [r for r in caplog.records if "compatibility search failed" in r.getMessage()]
    # Only the first part tried the compatibility call; every part got a vehicle query.
    assert sum("compatibility_filter" in c for c in calls) == 1
    assert [c["q"] for c in calls if "compatibility_filter" not in c] == [
        f"{p} BMW 320d 2014" for p in parts
    ]


async def test_compat_retried_and_logged_again_after_window(caplog):
    calls: list = []
    adapter = EbayPartsAdapter()
    with caplog.at_level(logging.WARNING, logger=ebay_parts.__name__), \
         patch.object(EbayClient, "get", new=_fake_get(calls, compat_status=400)):
        await adapter.search("Engine oil", "BMW", "320d", 2014)
        await adapter.search("Oil filter", "BMW", "320d", 2014)
        adapter._compat_rejected_until = 0.0  # window elapsed (next poll)
        await adapter.search("Brake pads", "BMW", "320d", 2014)

    rejections = [r for r in caplog.records if "rejected the compatibility" in r.getMessage()]
    assert len(rejections) == 2
    assert "1 lookups skipped" in rejections[1].getMessage()
    assert sum("compatibility_filter" in c for c in calls) == 2


async def test_5xx_is_not_treated_as_rejection():
    calls: list = []
    adapter = EbayPartsAdapter()
    with patch.object(EbayClient, "get", new=_fake_get(calls, compat_status=503)):
        await adapter.search("Engine oil", "BMW", "320d", 2014)
        await adapter.search("Oil filter", "BMW", "320d", 2014)
    # Both parts retried compatibility; fallback is the broad keyword query.
    assert sum("compatibility_filter" in c for c in calls) == 2
    assert [c["q"] for c in calls if "compatibility_filter" not in c] == [
        "Engine oil BMW 320d", "Oil filter BMW 320d",
    ]


async def test_unknown_vehicle_skips_compatibility():
    calls: list = []
    with patch.object(EbayClient, "get", new=_fake_get(calls)):
        await EbayPartsAdapter().search("Engine oil", "Unknown", "320d", 2014)
    assert len(calls) == 1 and "compatibility_filter" not in calls[0]
