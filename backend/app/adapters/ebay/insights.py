"""
eBay Marketplace Insights adapter — real SOLD prices.

The Browse API (adapters/ebay/sold.py) only returns live listings, i.e. asking
prices. Marketplace Insights (GET /buy/marketplace_insights/v1_beta/item_sales/search)
returns items that actually sold in the last 90 days, with their sold price and date.
It is a restricted API: eBay must approve the app for the
https://api.ebay.com/oauth/api_scope/buy.marketplace.insights scope. So:

- Everything is gated behind settings.ebay_insights_enabled (default False).
- A 403 (not approved) or an OAuth failure for the scope is logged ONCE and the
  adapter returns [] for the rest of the process — it never breaks the pipeline.
- In stub mode (settings.ebay_stub) the stub adapter returns realistic fake sales.

Also here: fetch_item_status(), a Browse getItem check the sold tracker uses
(behind settings.sold_tracker_verify_enabled) to confirm a listing has ended.

Entry points: fetch_sold_observations(make, model) and fetch_item_status(item_id).
Every result is a SoldObservation (the record type shared with services/sold_tracker.py).
"""

import logging
import re
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone

import httpx

from config import settings

logger = logging.getLogger(__name__)

EBAY_INSIGHTS_URL = "https://api.ebay.com/buy/marketplace_insights/v1_beta/item_sales/search"
EBAY_INSIGHTS_SCOPE = "https://api.ebay.com/oauth/api_scope/buy.marketplace.insights"
EBAY_MOTORS_CATEGORY = "9801"
INSIGHTS_MAX_LOOKBACK_DAYS = 90   # eBay keeps 90 days of sales
SOURCE_INSIGHTS = "ebay_insights"

_YEAR_RE = re.compile(r"\b(19[89]\d|20\d{2})\b")
_MILES_FULL_RE = re.compile(r"\b(\d{1,3})[,.]?(\d{3})\s*(?:miles|mls|mi)\b", re.IGNORECASE)
_MILES_K_RE = re.compile(r"(?<![£$\d.,])\b(\d{1,3})\s*k\s*(?:miles|mls|mi)?\b", re.IGNORECASE)
_LEGACY_ID_RE = re.compile(r"^v1\|(\d+)\|")
_URL_ID_RE = re.compile(r"/itm/(?:[^/?#]*/)?(\d{9,15})")


@dataclass
class SoldObservation:
    """
    One car's end-of-listing evidence, from any source.

    end_reason: "sold" (eBay says sold), "ended_probably_sold", "ended_unsold",
    "relisted", or "asking" (a live listing — an asking price only).
    sold_price_pence is set ONLY for a real sale; last_asking_pence is always an
    asking price. services/sold_tracker.estimate_sale_price() turns either into a
    sale-price estimate.
    """
    title: str
    url: str
    source: str
    end_reason: str
    sold_price_pence: int | None = None
    last_asking_pence: int | None = None
    sold_at: datetime | None = None          # sale date, or best-known end date
    item_id: str = ""
    make: str | None = None
    model: str | None = None
    year: int | None = None
    mileage: int | None = None
    engine_cc: int | None = None
    fuel: str | None = None
    transmission: str | None = None
    variant: str | None = None
    performance: bool | None = None
    confidence: float = 1.0
    extra: dict = field(default_factory=dict)


@dataclass
class ItemStatus:
    """Browse getItem result for one listing: live, ended (with end date if known) or unknown."""
    state: str                      # "live" | "ended" | "unknown"
    ended_at: datetime | None = None


# Set after the first 403 / scope OAuth failure: Insights is not approved for this app.
_insights_unavailable = False


def reset_insights_state() -> None:
    """Forget a previous 403 (tests; or after eBay approves the app without a restart)."""
    global _insights_unavailable
    _insights_unavailable = False


def year_from_title(title: str) -> int | None:
    """First plausible registration year (1980–2099) in a title."""
    m = _YEAR_RE.search(title or "")
    return int(m.group(1)) if m else None


def mileage_from_title(title: str) -> int | None:
    """Mileage from "85,000 miles", "85000 MILES", "85k miles", "85K"; None if absent or silly."""
    title = title or ""
    m = _MILES_FULL_RE.search(title)
    if m:
        value = int(m.group(1) + m.group(2))
    else:
        m = _MILES_K_RE.search(title)
        if not m:
            return None
        value = int(m.group(1)) * 1000
    return value if 0 < value <= 400_000 else None


def legacy_item_id(item_id: str) -> str:
    """eBay RESTful id "v1|123456789012|0" → "123456789012" (unchanged if already plain)."""
    m = _LEGACY_ID_RE.match(item_id or "")
    return m.group(1) if m else (item_id or "")


def item_id_from_url(url: str) -> str | None:
    """The legacy item id in an eBay /itm/ URL, or None (LinkUp/dealer URLs)."""
    if "ebay." not in (url or ""):
        return None
    m = _URL_ID_RE.search(url)
    return m.group(1) if m else None


def _parse_ebay_datetime(value: str | None) -> datetime | None:
    """eBay ISO-8601 (…Z) → naive UTC datetime (the DB stores naive UTC); None if unparseable."""
    if not value:
        return None
    try:
        dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    if dt.tzinfo is not None:
        dt = dt.astimezone(timezone.utc).replace(tzinfo=None)
    return dt


def build_insights_params(make: str, model: str, now: datetime, lookback_days: int, limit: int = 200) -> dict:
    """Query params: Motors cars, used, GBP, sold within lookback_days, structured Make/Model."""
    days = max(1, min(lookback_days, INSIGHTS_MAX_LOOKBACK_DAYS))
    since = (now - timedelta(days=days)).strftime("%Y-%m-%dT%H:%M:%SZ")
    return {
        "category_ids": EBAY_MOTORS_CATEGORY,
        "filter": f"lastSoldDate:[{since}..],priceCurrency:GBP,conditionIds:{{3000}}",
        "aspect_filter": f"categoryId:{EBAY_MOTORS_CATEGORY},Make:{{{make}}},Model:{{{model}}}",
        "limit": str(limit),
    }


def parse_item_sales(data: dict, make: str | None = None, model: str | None = None) -> list[SoldObservation]:
    """
    itemSales[] → SoldObservation list. Skips items with no GBP lastSoldPrice or a
    non-positive price. Pounds → pence with round(). Year and mileage from the title.
    """
    observations: list[SoldObservation] = []
    for item in data.get("itemSales", []) or []:
        try:
            price = item.get("lastSoldPrice") or {}
            if price.get("currency", "GBP") != "GBP":
                continue
            pence = round(float(price["value"]) * 100)
            if pence <= 0:
                continue
            title = item.get("title", "") or ""
            raw_id = item.get("itemId", "") or ""
            legacy = legacy_item_id(raw_id)
            url = item.get("itemWebUrl") or (f"https://www.ebay.co.uk/itm/{legacy}" if legacy else "")
            if not url:
                continue
            observations.append(SoldObservation(
                title=title,
                url=url,
                source=SOURCE_INSIGHTS,
                end_reason="sold",
                sold_price_pence=pence,
                sold_at=_parse_ebay_datetime(item.get("lastSoldDate")),
                item_id=raw_id,
                make=make,
                model=model,
                year=year_from_title(title),
                mileage=mileage_from_title(title),
                confidence=1.0,
                extra={"total_sold_quantity": item.get("totalSoldQuantity")},
            ))
        except (KeyError, TypeError, ValueError) as exc:
            logger.warning("[INSIGHTS] skipping malformed item sale: %s", exc)
    return observations


class EbayInsightsAdapter:
    """Live Marketplace Insights client. Use fetch_sold_observations() rather than this directly."""

    def __init__(self, client=None) -> None:
        if client is None:
            from app.adapters.ebay.client import EbayClient
            client = EbayClient()
        self._client = client

    async def search_sold_items(self, make: str, model: str, lookback_days: int | None = None,
                                now: datetime | None = None) -> list[SoldObservation]:
        """Cars like make/model sold on eBay UK in the last lookback_days. [] on any failure."""
        global _insights_unavailable
        if _insights_unavailable:
            return []
        clean_make = make if make and make.lower() != "unknown" else ""
        clean_model = model if model and model.lower() != "unknown" else ""
        if not clean_make or not clean_model:
            return []
        days = lookback_days or settings.ebay_insights_lookback_days
        params = build_insights_params(clean_make, clean_model, now or datetime.utcnow(), days)
        try:
            data = await self._client.get_url(EBAY_INSIGHTS_URL, params, scope=EBAY_INSIGHTS_SCOPE)
        except httpx.HTTPStatusError as exc:
            if exc.response is not None and exc.response.status_code in (401, 403):
                _insights_unavailable = True
                logger.warning("[INSIGHTS] eBay Marketplace Insights returned %d — app not approved; "
                               "disabled for this process", exc.response.status_code)
            else:
                logger.warning("[INSIGHTS] search failed for %s %s: %s", clean_make, clean_model, exc)
            return []
        except Exception as exc:
            if type(exc).__name__ == "EbayAuthError":
                _insights_unavailable = True
                logger.warning("[INSIGHTS] OAuth for the Insights scope failed — disabled for this "
                               "process: %s", exc)
            else:
                logger.warning("[INSIGHTS] search failed for %s %s: %s", clean_make, clean_model, exc)
            return []
        observations = parse_item_sales(data, make=clean_make, model=clean_model)
        logger.info("[INSIGHTS] %s %s: %d sold in the last %d days", clean_make, clean_model,
                    len(observations), min(days, INSIGHTS_MAX_LOOKBACK_DAYS))
        return observations


def item_status_from_item(item: dict, now: datetime) -> ItemStatus:
    """
    Browse getItem payload → ItemStatus. Ended when itemEndDate is in the past or
    every estimatedAvailabilities entry is OUT_OF_STOCK; otherwise live.
    """
    end = _parse_ebay_datetime(item.get("itemEndDate"))
    if end is not None and end <= now:
        return ItemStatus("ended", end)
    availabilities = item.get("estimatedAvailabilities") or []
    statuses = {a.get("estimatedAvailabilityStatus") for a in availabilities if isinstance(a, dict)}
    if statuses and statuses <= {"OUT_OF_STOCK"}:
        return ItemStatus("ended", end)
    return ItemStatus("live", None)


async def fetch_item_status(item_id: str, now: datetime | None = None) -> ItemStatus:
    """
    Is this eBay listing still live? 404/410 → ended (end date unknown); other
    failures → unknown. Stub mode answers from the stub adapter.
    """
    now = now or datetime.utcnow()
    if settings.ebay_stub:
        from app.adapters.ebay.stub import EbayStubAdapter
        return await EbayStubAdapter().fetch_item_status(item_id, now)
    from app.adapters.ebay.client import EbayClient
    rest_id = item_id if item_id.startswith("v1|") else f"v1|{item_id}|0"
    try:
        item = await EbayClient().get_item(rest_id)
    except httpx.HTTPStatusError as exc:
        if exc.response is not None and exc.response.status_code in (404, 410):
            return ItemStatus("ended", None)
        logger.warning("[SOLD TRACKER] getItem %s failed: %s", item_id, exc)
        return ItemStatus("unknown", None)
    except Exception as exc:
        logger.warning("[SOLD TRACKER] getItem %s failed: %s", item_id, exc)
        return ItemStatus("unknown", None)
    return item_status_from_item(item, now)


async def fetch_sold_observations(make: str, model: str, lookback_days: int | None = None) -> list[SoldObservation]:
    """
    Real eBay UK sales of make/model. [] unless settings.ebay_insights_enabled;
    stub data in stub mode; never raises.
    """
    if not settings.ebay_insights_enabled:
        return []
    try:
        if settings.ebay_stub:
            from app.adapters.ebay.stub import EbayStubAdapter
            return await EbayStubAdapter().search_sold_items(make, model, lookback_days)
        return await EbayInsightsAdapter().search_sold_items(make, model, lookback_days)
    except Exception:
        logger.error("[INSIGHTS] unexpected failure for %s %s", make, model, exc_info=True)
        return []
