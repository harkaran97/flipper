"""
ebay.py

eBay Parts adapter for the multi-source parts pricing service.
Uses the eBay Browse API, category 33743 (Car Parts & Accessories).
Filters to UK location and delivery only.

Search order for a part:
  1. compatibility_filter search (vehicle-tagged parts). eBay's syntax is
     semicolon-separated name:value pairs, e.g. `Year:2014;Make:BMW;Model:320d`.
     The comma-separated form we used to send was rejected with 400 Bad Request.
  2. If eBay rejects the compatibility request (any 4xx), a keyword query that
     names the vehicle, "{part} {make} {model} {year}", in the same category.
     The rejection is logged once per window (not per part) and the
     compatibility call is skipped for the rest of that window.
  3. If that still finds nothing (or compatibility returned 0), the broader
     keyword query "{part} {make} {model}".
A failed search never fails the part: the adapter returns [] at worst.

Uses stub when PARTS_STUB=true OR EBAY_PARTS_LIVE=false.
"""
import logging
import re
import time

import httpx

from app.adapters.parts.base import BasePartsSupplierAdapter
from app.adapters.parts.stub import StubPartsAdapter
from app.schemas.parts_pricing import PartResult
from config import settings

logger = logging.getLogger(__name__)

EBAY_PARTS_CATEGORY = "33743"
EBAY_BROWSE_BASE = "https://api.ebay.com/buy/browse/v1"
UK_FILTER = "itemLocationCountry:GB,deliveryCountry:GB"

# After eBay rejects the compatibility request, skip it (and stay quiet about it)
# for this long. Covers a whole poll's parts lookups, so the warning appears once
# per poll rather than once per part.
COMPAT_REJECTION_WINDOW_SECONDS = 30 * 60


def build_compatibility_filter(year: int, make: str, model: str) -> str:
    """
    Builds an eBay Browse `compatibility_filter` value.

    eBay expects semicolon-separated `Name:Value` pairs, e.g.
    `Year:2014;Make:BMW;Model:3 Series`. ';' and ':' are the syntax, so they are
    removed from values; whitespace is collapsed. Spaces and commas are allowed
    in values (httpx URL-encodes them).
    """
    def clean(value) -> str:
        return re.sub(r"\s+", " ", re.sub(r"[;:]", " ", str(value))).strip()

    return f"Year:{clean(year)};Make:{clean(make)};Model:{clean(model)}"

_CONDITION_MAP = {
    "NEW": "new",
    "LIKE_NEW": "new",
    "VERY_GOOD": "reconditioned",
    "GOOD": "used",
    "ACCEPTABLE": "used",
    "FOR_PARTS_OR_NOT_WORKING": "used",
}


class EbayPartsAdapter(BasePartsSupplierAdapter):
    """
    Queries eBay Browse API for UK car parts listings.
    Returns top 5 results sorted by total cost (part + shipping).
    """

    def __init__(self) -> None:
        # monotonic time until which the compatibility call is skipped after a 4xx
        self._compat_rejected_until: float = 0.0
        self._compat_rejections_suppressed: int = 0

    async def search(
        self,
        part_name: str,
        make: str,
        model: str,
        year: int,
        session=None,
    ) -> list[PartResult]:
        if settings.parts_stub or not settings.ebay_parts_live:
            stub = StubPartsAdapter()
            return await stub.search(part_name, make, model, year)
        try:
            return await self._live_search(part_name, make, model, year, session=session)
        except Exception as exc:
            logger.warning("EbayPartsAdapter error for '%s': %s", part_name, exc)
            return []

    async def _live_search(
        self,
        part_name: str,
        make: str,
        model: str,
        year: int,
        session=None,
    ) -> list[PartResult]:
        """
        Searches eBay Parts & Accessories using compatibility_filter.
        Returns only parts tagged as compatible with the specific vehicle.
        Falls back to keyword search when eBay rejects the compatibility
        request (vehicle keyword query first) or when it returns 0 results.
        """
        from app.adapters.ebay.client import EbayClient
        client = EbayClient()

        # Primary: compatibility filter search (vehicle-specific).
        # None = eBay rejected the request; [] = accepted but nothing found.
        search_method = "compatibility"
        results = await self._compatibility_search(
            client, part_name, make, model, year
        )

        if results is None:
            # eBay rejected the compatibility request: name the vehicle in the
            # query instead, same category, no compatibility filter.
            search_method = "keyword_vehicle"
            results = await self._keyword_search(
                client, part_name, make, model, year=year
            )

        # Fallback: keyword search without the year if nothing found yet.
        # This handles cases where sellers haven't tagged compatibility,
        # which is common for older/rarer vehicles
        if not results:
            search_method = "keyword"
            logger.info(
                "EbayPartsAdapter: no vehicle-specific results for '%s' "
                "%s %s %s — falling back to keyword search",
                part_name, make, model, year,
            )
            results = await self._keyword_search(client, part_name, make, model)

        results.sort(key=lambda r: r.total_cost_pence)

        if session is not None and results:
            await self._record_observations(
                session, part_name, make, model, year, results, search_method
            )

        return results[:5]

    async def _record_observations(
        self,
        session,
        part_name: str,
        make: str,
        model: str,
        year: int,
        results: list[PartResult],
        search_method: str,
    ) -> None:
        """
        Records price observations from a live eBay fetch.
        One row per result per day. Skips if already recorded today.
        Fails silently — never blocks the pipeline.
        """
        from app.models.parts_price_observation import PartsPriceObservation
        from sqlalchemy import select
        from datetime import date
        import re

        if not results or not session:
            return

        today = date.today()
        normalised = re.sub(r"[^a-z0-9 ]", "", part_name.lower().strip())

        try:
            # Savepoint: a failed write must not roll back the estimator's session
            async with session.begin_nested():
                for result in results:
                    existing = await session.execute(
                        select(PartsPriceObservation).where(
                            PartsPriceObservation.part_name_normalised == normalised,
                            PartsPriceObservation.make == make,
                            PartsPriceObservation.model == model,
                            PartsPriceObservation.year == year,
                            PartsPriceObservation.supplier == result.supplier,
                            PartsPriceObservation.condition == result.condition,
                            PartsPriceObservation.observed_date == today,
                        )
                    )
                    if existing.scalar_one_or_none() is not None:
                        continue

                    session.add(PartsPriceObservation(
                        part_name=part_name,
                        part_name_normalised=normalised,
                        make=make,
                        model=model,
                        year=year,
                        supplier=result.supplier,
                        condition=result.condition,
                        base_price_pence=result.base_price_pence,
                        delivery_pence=result.delivery_pence,
                        total_cost_pence=result.total_cost_pence,
                        search_method=search_method,
                        ebay_item_url=result.url or None,
                        observed_date=today,
                    ))

                await session.flush()
                logger.debug(
                    "[PARTS_OBS] %d observation(s) — '%s' %s %s %d via %s",
                    len(results), part_name, make, model, year, search_method,
                )
        except Exception as exc:
            logger.warning("[PARTS_OBS] Failed to record: %s", exc)

    async def _compatibility_search(
        self,
        client,
        part_name: str,
        make: str,
        model: str,
        year: int,
    ) -> list[PartResult] | None:
        """
        Uses eBay compatibility_filter to find vehicle-specific parts.
        Only fires when make, model, and year are all known.

        Returns:
            results (possibly empty) when eBay accepted the request;
            [] when vehicle data is insufficient or the call failed for a
            non-4xx reason (network, 5xx); None when eBay rejected the request
            with a 4xx, now or within the rejection window. On None the caller
            uses a vehicle keyword query.
        """
        # Skip compatibility search if vehicle data is incomplete
        if (
            not make or make.lower() == "unknown"
            or not model or model.lower() == "unknown"
            or not year or year < 1990
        ):
            logger.debug(
                "EbayPartsAdapter: skipping compatibility search — "
                "insufficient vehicle data (make=%s model=%s year=%s)",
                make, model, year,
            )
            return []

        if time.monotonic() < self._compat_rejected_until:
            self._compat_rejections_suppressed += 1
            return None

        params = self.build_compatibility_params(part_name, make, model, year)

        try:
            data = await client.get("/item_summary/search", params)
        except httpx.HTTPStatusError as exc:
            status = exc.response.status_code
            if status == 400:
                self._note_compat_rejection(status, exc)
                return None
            if 400 < status < 500:
                # Rate limit / auth: not a syntax rejection — fall back for this part only
                logger.warning(
                    "EbayPartsAdapter: compatibility search HTTP %d for '%s'", status, part_name
                )
                return None
            logger.warning(
                "EbayPartsAdapter: compatibility search failed for '%s': %s",
                part_name, exc,
            )
            return []
        except Exception as exc:
            logger.warning(
                "EbayPartsAdapter: compatibility search failed for '%s': %s",
                part_name, exc,
            )
            return []

        items = data.get("itemSummaries", [])
        logger.info(
            "EbayPartsAdapter: compatibility search '%s' for %s %s %d "
            "returned %d results",
            part_name, make, model, year, len(items),
        )
        return self._parse_items(items, part_name)

    @staticmethod
    def build_compatibility_params(
        part_name: str, make: str, model: str, year: int
    ) -> dict:
        """Query params for the compatibility_filter search."""
        return {
            "q": part_name,
            "category_ids": EBAY_PARTS_CATEGORY,
            "compatibility_filter": build_compatibility_filter(year, make, model),
            "filter": UK_FILTER,
            "sort": "price",
            "limit": "10",
        }

    def _note_compat_rejection(self, status: int, exc: httpx.HTTPStatusError) -> None:
        """
        Records a 4xx from the compatibility call: one warning per rejection
        window (with how many lookups were skipped in the previous one), then
        the compatibility call is skipped until the window ends.
        """
        suppressed = self._compat_rejections_suppressed
        self._compat_rejections_suppressed = 0
        self._compat_rejected_until = time.monotonic() + COMPAT_REJECTION_WINDOW_SECONDS
        try:
            body = exc.response.text[:300]
        except Exception:
            body = ""
        logger.warning(
            "EbayPartsAdapter: eBay rejected the compatibility search (%d); "
            "using vehicle keyword queries for the next %d min "
            "(%d lookups skipped in the previous window). %s | %s",
            status, COMPAT_REJECTION_WINDOW_SECONDS // 60, suppressed, exc, body,
        )

    async def _keyword_search(
        self,
        client,
        part_name: str,
        make: str,
        model: str,
        year: int | None = None,
    ) -> list[PartResult]:
        """
        Keyword search in the parts category, without the compatibility filter.
        With `year` the query names the full vehicle ("{part} {make} {model} {year}"),
        used when eBay rejects the compatibility request. Without it, the
        broader "{part} {make} {model}" query.
        """
        params = self.build_keyword_params(part_name, make, model, year)
        query = params["q"]

        try:
            data = await client.get("/item_summary/search", params)
            items = data.get("itemSummaries", [])
            logger.info(
                "EbayPartsAdapter: keyword search '%s' returned %d results",
                query, len(items),
            )
            return self._parse_items(items, part_name)
        except Exception as exc:
            logger.warning(
                "EbayPartsAdapter: keyword search failed for '%s': %s",
                query, exc,
            )
            return []

    @staticmethod
    def build_keyword_params(
        part_name: str, make: str, model: str, year: int | None = None
    ) -> dict:
        """Query params for a keyword search (no compatibility filter)."""
        terms = [part_name, make, model, str(year) if year else ""]
        query = " ".join(t.strip() for t in terms if t and t.strip())
        return {
            "q": query,
            "category_ids": EBAY_PARTS_CATEGORY,
            "filter": UK_FILTER,
            "sort": "price",
            "limit": "10",
        }

    def _parse_items(self, items: list[dict], part_name: str) -> list[PartResult]:
        """
        Parses eBay item summaries into PartResult objects.
        Skips items with missing price data. Never raises.
        """
        results = []
        for item in items:
            try:
                base_price_pence = int(
                    round(float(item["price"]["value"]) * 100)
                )
                shipping_options = item.get("shippingOptions", [])
                if shipping_options:
                    ship_cost = float(
                        shipping_options[0]
                        .get("shippingCost", {})
                        .get("value", 0)
                    )
                    delivery_pence = int(ship_cost * 100)
                else:
                    delivery_pence = 0

                condition_raw = item.get("condition", "GOOD")
                condition = _CONDITION_MAP.get(condition_raw, "used")

                results.append(PartResult(
                    supplier="eBay",
                    supplier_logo_key="ebay",
                    part_description=item.get("title", part_name)[:200],
                    part_number=None,
                    condition=condition,
                    base_price_pence=base_price_pence,
                    delivery_pence=delivery_pence,
                    total_cost_pence=base_price_pence + delivery_pence,
                    availability="in_stock",
                    url=item.get("itemWebUrl", ""),
                    price_confidence="live",
                ))
            except (KeyError, ValueError, TypeError) as exc:
                logger.debug(
                    "EbayPartsAdapter: skipping item due to parse error: %s", exc
                )
                continue
        return results
