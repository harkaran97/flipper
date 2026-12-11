"""
test_ebay_insights.py

Unit tests for the eBay Marketplace Insights adapter (adapters/ebay/insights.py):
response parsing (pence rounding, GBP only, malformed items), query params, title
year/mileage helpers, item ids, the 403 "not approved" path (logged once, [] and no
further calls), the settings gate, stub mode, getItem status parsing, and the
EbayClient scope parameter staying backward compatible.

Run from repo root:
    python3 -m pytest tests/unit/test_ebay_insights.py -v
"""
import logging
import os
import sys
from datetime import datetime, timedelta

import httpx
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "../../backend"))

from app.adapters.ebay import insights
from app.adapters.ebay.insights import (
    EBAY_INSIGHTS_SCOPE,
    EBAY_INSIGHTS_URL,
    EbayInsightsAdapter,
    ItemStatus,
    build_insights_params,
    item_id_from_url,
    item_status_from_item,
    legacy_item_id,
    mileage_from_title,
    parse_item_sales,
    year_from_title,
)
from config import settings

NOW = datetime(2026, 12, 11, 12, 0, 0)


def _sale(item_id="v1|123456789012|0", price="4250.50", currency="GBP", title="2015 BMW 320d M Sport 85k miles",
          date="2026-11-20T10:15:00.000Z", url=None):
    item = {"itemId": item_id, "title": title, "lastSoldDate": date, "totalSoldQuantity": 1,
            "lastSoldPrice": {"value": price, "currency": currency}}
    if url:
        item["itemWebUrl"] = url
    return item


@pytest.fixture(autouse=True)
def _reset():
    insights.reset_insights_state()
    yield
    insights.reset_insights_state()


# ── parsing ────────────────────────────────────────────────────────────────

def test_parse_item_sales_basic_fields():
    [obs] = parse_item_sales({"itemSales": [_sale()]}, make="BMW", model="3 Series")
    assert obs.sold_price_pence == 425050
    assert obs.source == "ebay_insights"
    assert obs.end_reason == "sold"
    assert obs.last_asking_pence is None
    assert obs.sold_at == datetime(2026, 11, 20, 10, 15)
    assert obs.sold_at.tzinfo is None
    assert obs.year == 2015
    assert obs.mileage == 85000
    assert obs.url == "https://www.ebay.co.uk/itm/123456789012"
    assert obs.item_id == "v1|123456789012|0"
    assert (obs.make, obs.model) == ("BMW", "3 Series")
    assert obs.extra["total_sold_quantity"] == 1


def test_parse_uses_item_web_url_when_given():
    [obs] = parse_item_sales({"itemSales": [_sale(url="https://www.ebay.co.uk/itm/999")]})
    assert obs.url == "https://www.ebay.co.uk/itm/999"


def test_parse_rounds_pounds_to_pence():
    [obs] = parse_item_sales({"itemSales": [_sale(price="19.99")]})
    assert obs.sold_price_pence == 1999


def test_parse_skips_non_gbp_zero_and_malformed():
    data = {"itemSales": [
        _sale(currency="EUR"),
        _sale(price="0"),
        _sale(price="abc"),
        {"itemId": "v1|1|0", "title": "no price"},
        _sale(item_id="v1|222222222222|0"),
    ]}
    result = parse_item_sales(data)
    assert [o.item_id for o in result] == ["v1|222222222222|0"]


def test_parse_empty_and_missing():
    assert parse_item_sales({}) == []
    assert parse_item_sales({"itemSales": None}) == []


def test_parse_missing_date_is_none():
    [obs] = parse_item_sales({"itemSales": [_sale(date=None)]})
    assert obs.sold_at is None


# ── helpers ────────────────────────────────────────────────────────────────

@pytest.mark.parametrize("title,expected", [
    ("2015 BMW 320D M SPORT", 2015),
    ("VW GOLF GT TDI 2009 FSH", 2009),
    ("FORD FOCUS 1.6", None),
    ("BMW 320d 1995cc", None),
])
def test_year_from_title(title, expected):
    assert year_from_title(title) == expected


@pytest.mark.parametrize("title,expected", [
    ("2015 BMW 320d 85,000 miles", 85000),
    ("2015 BMW 320d 85000 MILES", 85000),
    ("GOLF GTD 112K MILES", 112000),
    ("golf 99k", 99000),
    ("Golf 1.6 TDI", None),
    ("Golf 2.0 TDI 140", None),
    ("Golf 999,999 miles", None),
    ("Golf GT £3.5k ono", None),
    ("Golf GT £3k ono", None),
])
def test_mileage_from_title(title, expected):
    assert mileage_from_title(title) == expected


def test_item_ids():
    assert legacy_item_id("v1|123456789012|0") == "123456789012"
    assert legacy_item_id("123456789012") == "123456789012"
    assert legacy_item_id("") == ""
    assert item_id_from_url("https://www.ebay.co.uk/itm/123456789012") == "123456789012"
    assert item_id_from_url("https://www.ebay.co.uk/itm/vw-golf-gt/123456789012?hash=x") == "123456789012"
    assert item_id_from_url("https://www.autotrader.co.uk/car-details/202312345678") is None
    assert item_id_from_url("https://www.ebay.co.uk/itm/comp_stub_bmw") is None


def test_build_params_filters_and_caps_lookback():
    p = build_insights_params("Volkswagen", "Golf", NOW, 365)
    assert p["category_ids"] == "9801"
    assert p["aspect_filter"] == "categoryId:9801,Make:{Volkswagen},Model:{Golf}"
    assert "lastSoldDate:[2026-09-12T12:00:00Z..]" in p["filter"]   # capped at 90 days
    assert "priceCurrency:GBP" in p["filter"]
    assert p["limit"] == "200"
    p30 = build_insights_params("Volkswagen", "Golf", NOW, 30)
    assert "lastSoldDate:[2026-11-11T12:00:00Z..]" in p30["filter"]


# ── live adapter with a fake client ────────────────────────────────────────

class _FakeClient:
    def __init__(self, status=200, payload=None, exc=None):
        self.status, self.payload, self.exc = status, payload or {"itemSales": [_sale()]}, exc
        self.calls = []

    async def get_url(self, url, params, scope=None):
        self.calls.append((url, params, scope))
        if self.exc:
            raise self.exc
        if self.status != 200:
            req = httpx.Request("GET", url)
            raise httpx.HTTPStatusError("boom", request=req, response=httpx.Response(self.status, request=req))
        return self.payload


@pytest.mark.asyncio
async def test_adapter_calls_insights_with_scope():
    client = _FakeClient()
    result = await EbayInsightsAdapter(client).search_sold_items("BMW", "3 Series", 90, now=NOW)
    assert len(result) == 1
    url, params, scope = client.calls[0]
    assert url == EBAY_INSIGHTS_URL
    assert scope == EBAY_INSIGHTS_SCOPE
    assert "Make:{BMW}" in params["aspect_filter"]


@pytest.mark.asyncio
async def test_403_logs_once_returns_empty_and_stops_calling(caplog):
    client = _FakeClient(status=403)
    adapter = EbayInsightsAdapter(client)
    with caplog.at_level(logging.WARNING):
        assert await adapter.search_sold_items("BMW", "3 Series", now=NOW) == []
        assert await adapter.search_sold_items("Ford", "Focus", now=NOW) == []
        assert await EbayInsightsAdapter(client).search_sold_items("VW", "Golf", now=NOW) == []
    assert len(client.calls) == 1
    assert sum("not approved" in r.message for r in caplog.records) == 1


@pytest.mark.asyncio
async def test_500_does_not_disable():
    client = _FakeClient(status=500)
    adapter = EbayInsightsAdapter(client)
    assert await adapter.search_sold_items("BMW", "3 Series", now=NOW) == []
    assert await adapter.search_sold_items("BMW", "3 Series", now=NOW) == []
    assert len(client.calls) == 2


@pytest.mark.asyncio
async def test_auth_error_disables():
    from app.adapters.ebay.client import EbayAuthError
    client = _FakeClient(exc=EbayAuthError("invalid_scope"))
    adapter = EbayInsightsAdapter(client)
    assert await adapter.search_sold_items("BMW", "3 Series", now=NOW) == []
    assert await adapter.search_sold_items("BMW", "3 Series", now=NOW) == []
    assert len(client.calls) == 1


@pytest.mark.asyncio
async def test_network_error_returns_empty():
    client = _FakeClient(exc=httpx.ConnectError("down"))
    assert await EbayInsightsAdapter(client).search_sold_items("BMW", "3 Series", now=NOW) == []


@pytest.mark.asyncio
async def test_unknown_make_model_makes_no_call():
    client = _FakeClient()
    assert await EbayInsightsAdapter(client).search_sold_items("Unknown", "Golf", now=NOW) == []
    assert await EbayInsightsAdapter(client).search_sold_items("VW", "", now=NOW) == []
    assert client.calls == []


# ── gate + stub ────────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_gate_off_returns_empty(monkeypatch):
    monkeypatch.setattr(settings, "ebay_insights_enabled", False)
    monkeypatch.setattr(settings, "ebay_stub", True)
    assert await insights.fetch_sold_observations("Volkswagen", "Golf") == []


@pytest.mark.asyncio
async def test_stub_mode_returns_realistic_sales(monkeypatch):
    monkeypatch.setattr(settings, "ebay_insights_enabled", True)
    monkeypatch.setattr(settings, "ebay_stub", True)
    sales = await insights.fetch_sold_observations("Volkswagen", "Golf")
    assert len(sales) >= 7
    for s in sales:
        assert s.end_reason == "sold" and s.source == "ebay_insights"
        assert isinstance(s.sold_price_pence, int) and s.sold_price_pence > 0
        assert s.last_asking_pence is None
        assert s.sold_at is not None and s.year and s.mileage
        assert s.url.startswith("https://www.ebay.co.uk/itm/")
        assert year_from_title(s.title) == s.year
        assert mileage_from_title(s.title) == s.mileage
    assert len({s.url for s in sales}) == len(sales)
    recent = await insights.fetch_sold_observations("Volkswagen", "Golf", lookback_days=10)
    assert 0 < len(recent) < len(sales)


@pytest.mark.asyncio
async def test_stub_unknown_model_is_empty(monkeypatch):
    monkeypatch.setattr(settings, "ebay_insights_enabled", True)
    monkeypatch.setattr(settings, "ebay_stub", True)
    assert await insights.fetch_sold_observations("unknown", "unknown") == []


# ── getItem status ─────────────────────────────────────────────────────────

def test_item_status_from_item():
    past = (NOW - timedelta(days=2)).strftime("%Y-%m-%dT%H:%M:%S.000Z")
    future = (NOW + timedelta(days=20)).strftime("%Y-%m-%dT%H:%M:%S.000Z")
    ended = item_status_from_item({"itemEndDate": past}, NOW)
    assert ended.state == "ended" and ended.ended_at == NOW - timedelta(days=2)
    assert item_status_from_item({"itemEndDate": future}, NOW).state == "live"
    assert item_status_from_item({}, NOW).state == "live"
    oos = item_status_from_item({"estimatedAvailabilities": [{"estimatedAvailabilityStatus": "OUT_OF_STOCK"}]}, NOW)
    assert oos.state == "ended" and oos.ended_at is None
    assert item_status_from_item(
        {"estimatedAvailabilities": [{"estimatedAvailabilityStatus": "IN_STOCK"}]}, NOW).state == "live"


@pytest.mark.asyncio
async def test_fetch_item_status_stub(monkeypatch):
    monkeypatch.setattr(settings, "ebay_stub", True)
    assert (await insights.fetch_item_status("123456789012", NOW)).state == "ended"
    assert (await insights.fetch_item_status("v1|123456789011|0", NOW)).state == "live"
    assert (await insights.fetch_item_status("v1|123456789010|0", NOW)).state == "ended"
    assert (await insights.fetch_item_status("abc", NOW)) == ItemStatus("unknown", None)


# ── EbayClient scope parameter ─────────────────────────────────────────────

@pytest.mark.asyncio
async def test_client_scope_tokens_are_separate_and_default_unchanged(monkeypatch):
    from app.adapters.ebay import client as client_mod
    from app.adapters.ebay.client import EBAY_OAUTH_SCOPE, EbayClient

    monkeypatch.setattr(settings, "ebay_app_id", "app")
    monkeypatch.setattr(settings, "ebay_cert_id", "cert")
    monkeypatch.setattr(EbayClient, "_token", None)
    monkeypatch.setattr(EbayClient, "_token_expiry", 0.0)
    monkeypatch.setattr(EbayClient, "_scoped_tokens", {})
    requested = []

    def handler(request: httpx.Request) -> httpx.Response:
        scope = dict(x.split("=", 1) for x in request.content.decode().split("&"))["scope"]
        requested.append(scope)
        return httpx.Response(200, json={"access_token": f"tok{len(requested)}", "expires_in": 7200})

    c = EbayClient()
    c._http = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    assert await c.get_token() == "tok1"
    assert await c.get_token() == "tok1"                       # cached
    assert await c.get_token(EBAY_INSIGHTS_SCOPE) == "tok2"
    assert await c.get_token(EBAY_INSIGHTS_SCOPE) == "tok2"    # cached separately
    assert await c.get_token() == "tok1"
    assert EbayClient._token == "tok1"
    from urllib.parse import unquote
    assert [unquote(s) for s in requested] == [EBAY_OAUTH_SCOPE, EBAY_INSIGHTS_SCOPE]
    assert client_mod.EBAY_OAUTH_SCOPE == "https://api.ebay.com/oauth/api_scope"
