"""
eBay comparables adapter (live).

Implements BaseSoldAdapter using the eBay Browse API. IMPORTANT: the Browse API
returns only LIVE listings, so these are ASKING prices of similar cars for sale,
not sold prices. services/comparables.py cleans them and converts asking → sale.
Real sold prices need the Marketplace Insights API (not approved yet).
Only used when EBAY_STUB=false.
"""

import logging

import re

from app.adapters.base import BaseSoldAdapter, SoldListing
from app.adapters.ebay.client import EbayClient
from app.adapters.ebay.listings import extract_vehicle_from_item

logger = logging.getLogger(__name__)

EBAY_MOTORS_CATEGORY = "9801"
_YEAR_RE = re.compile(r"\b(19[89]\d|20\d{2})\b")


def _mostly_this_model(items: list[dict], model: str, share: float = 0.3) -> bool:
    """True when at least `share` of the result titles name the model's first word."""
    word = (model or "").lower().split()[0] if model and model.split() else ""
    if not word:
        return True
    titles = [(i.get("title") or "").lower() for i in items]
    hits = sum(1 for t in titles if word in t)
    return hits >= share * len(titles)


class EbaySoldAdapter(BaseSoldAdapter):
    """Fetches comparable cars currently for sale from the eBay Browse API."""

    supports_keywords = True   # search_sold takes keywords= (performance-model badge words)

    def __init__(self) -> None:
        self._client = EbayClient()

    async def search_sold(self, make: str, model: str, year: int,
                          keywords: str | None = None) -> list[SoldListing]:
        """
        Cars for sale like this one (asking prices), up to 200.

        1. eBay's structured Make/Model fields (aspect_filter) — no title matching.
           For a performance model `keywords` ("Golf R", "1 Series M135i") are sent as
           q= alongside, so the 200 results are that model rather than every Golf.
        2. If that errors or finds nothing (our model names can be messy), a text
           search for "make model" (or "make keywords") WITHOUT the year — exact-year
           text matching was why most cars got 0–6 comparables.
        No year filter: generation and year are decided per car by vehicle_identity
        matching. Year is read from each title here; year, mileage and spec for
        shortlisted comparables come from fetch_comparable_details().
        """
        clean_make = make if make and make.lower() != "unknown" else ""
        clean_model = model if model and model.lower() != "unknown" else ""
        if not clean_make or not clean_model:
            logger.warning("eBay comparables skipped — make/model unknown (make=%s, model=%s)", make, model)
            return []

        base = {
            "category_ids": EBAY_MOTORS_CATEGORY,
            "filter": "conditionIds:{3000},priceCurrency:GBP",
            "limit": "200",
        }
        items: list[dict] = []
        structured = {
            **base,
            "aspect_filter": f"categoryId:{EBAY_MOTORS_CATEGORY},Make:{{{clean_make}}},Model:{{{clean_model}}}",
        }
        if keywords:
            structured["q"] = keywords
        try:
            data = await self._client.get("/item_summary/search", structured)
            items = data.get("itemSummaries", []) or []
            logger.info("eBay comparables (structured Make=%s Model=%s q=%r): %d results",
                        clean_make, clean_model, keywords, len(items))
        except Exception as exc:
            logger.warning("eBay structured comparables search failed (%s) — falling back to text", exc)

        if items and not _mostly_this_model(items, clean_model):
            # eBay drops an aspect_filter value it doesn't know and returns the whole
            # category: 200 unrelated cars. Fall back to the text search.
            logger.warning("eBay structured search for %s %s returned other models — using text search",
                           clean_make, clean_model)
            items = []

        if not items:
            query = f"{clean_make} {keywords or clean_model}"
            data = await self._client.get("/item_summary/search", {**base, "q": query})
            items = data.get("itemSummaries", []) or []
            logger.info("eBay comparables (text %r, no year): %d results", query, len(items))

        listings = []
        for item in items:
            try:
                price_value = item.get("price", {}).get("value", "0")
                title = item["title"]
                year_m = _YEAR_RE.search(title)
                listings.append(SoldListing(
                    title=title,
                    sold_price_pence=round(float(price_value) * 100),
                    year=int(year_m.group(1)) if year_m else 0,
                    make=make,
                    model=model,
                    url=item.get("itemWebUrl", ""),
                    item_id=item.get("itemId", ""),
                ))
            except (KeyError, ValueError) as e:
                logger.warning("Skipping malformed eBay comparable: %s", e)
        return listings

    async def fetch_comparable_details(self, item_id: str) -> dict | None:
        """
        A comparable's item specifics, from the full item: year, mileage, make, model
        (eBay's Model text, which often carries the variant), engine_cc, fuel_type,
        transmission, plus the item title. None on failure.
        """
        try:
            item = await self._client.get_item(item_id)
        except Exception as exc:
            logger.warning("eBay item details failed for %s: %s", item_id, exc)
            return None
        vehicle, _missing = extract_vehicle_from_item(item)
        return {
            "year": vehicle.get("year") or None,
            "mileage": vehicle.get("mileage"),
            "make": vehicle.get("make"),
            "model": vehicle.get("model"),
            "engine_cc": vehicle.get("engine_cc"),
            "fuel_type": vehicle.get("fuel_type"),
            "transmission": vehicle.get("transmission"),
            "title": item.get("title", ""),
        }

    async def fetch_vehicle_details(self, item_id: str) -> tuple[int | None, int | None]:
        """(year, mileage) from a listing's full item specifics; (None, None) on failure."""
        details = await self.fetch_comparable_details(item_id)
        if not details:
            return None, None
        return details["year"], details["mileage"]
