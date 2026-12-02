"""
LinkUp live search adapter (market value comparables).

Returns raw search results only. Flipper parses prices and computes every value
itself (services/comparables.py) — LinkUp is never asked for a median or count.
"""
import asyncio
import logging
from datetime import date, timedelta

from app.adapters.linkup.client import get_client

logger = logging.getLogger(__name__)


def build_comparables_query(
    make: str,
    model: str,
    year: int,
    trim: str | None,
    fuel_type: str | None,
    engine_cc: int | None,
    mileage: int | None,
) -> str:
    """
    Facts only — no instructions to compute. LinkUp finds pages; Flipper parses
    prices and does every calculation.
    e.g. "2018 Nissan Juke Tekna 1.2L petrol for sale UK 60,000 miles"
    """
    clean_make = make.strip() if make and make.lower() != "unknown" else ""
    clean_model = model.strip() if model and model.lower() != "unknown" else ""
    if clean_make and clean_model.lower().startswith(clean_make.lower()):
        clean_make = ""
    parts = [
        str(year) if year and year > 1979 else "",
        clean_make,
        clean_model,
        trim if trim and trim.lower() not in ("unknown", "none") and trim.lower() not in clean_model.lower() else "",
        f"{round(engine_cc / 1000, 1)}L" if engine_cc and engine_cc > 0 else "",
        fuel_type.lower() if fuel_type and fuel_type.lower() not in ("unknown", "none") else "",
        "for sale UK",
        f"{mileage_band(mileage):,} miles" if mileage_band(mileage) else "",
    ]
    return " ".join(p for p in parts if p)


def mileage_band(mileage: int | None) -> int | None:
    """Nearest 10,000 miles; None when unknown."""
    if not mileage or mileage <= 0:
        return None
    return max(10_000, int(round(mileage / 10_000.0)) * 10_000)


def _as_dicts(raw) -> list[dict]:
    """Normalise the SDK's search results (objects or dicts) to plain dicts."""
    results = getattr(raw, "results", None)
    if results is None and isinstance(raw, dict):
        results = raw.get("results", [])
    out = []
    for r in results or []:
        if isinstance(r, dict):
            out.append({"name": r.get("name"), "url": r.get("url"), "content": r.get("content")})
        else:
            out.append({"name": getattr(r, "name", None), "url": getattr(r, "url", None),
                        "content": getattr(r, "content", None)})
    return out


async def search_comparables_raw(query: str) -> list[dict]:
    """
    Raw LinkUp search results for a comparables query: cheapest tier ("flash"),
    raw "searchResults" (no generated answer), last 90 days, up to 20 results.
    """
    client = get_client()
    raw = await asyncio.to_thread(
        client.search,
        query=query,
        depth="flash",
        output_type="searchResults",
        from_date=date.today() - timedelta(days=90),
        max_results=20,
    )
    results = _as_dicts(raw)
    logger.info("[LINKUP] flash search returned %d results for query=%r", len(results), query)
    return results
