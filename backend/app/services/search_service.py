"""
search_service.py

ALL LinkUp web search calls go through this module. No exceptions.

LinkUp fires ONLY for:
1. Market value comparables — raw results at the cheapest tier, cached per model for
   30 days (TASK_041); acts as a cross-check on eBay asking prices
2. Parts price lookup for repair estimation

Never called for:
- Opportunity discovery
- Fault intelligence
"""
import logging

from app.adapters.linkup.stub import PARTS_STUB_DEFAULT, PARTS_STUB_RESULTS
import app.adapters.linkup.search as linkup_search
from config import settings

logger = logging.getLogger(__name__)


def stub_comparable_results(make: str, model: str, year: int) -> list[dict]:
    """Realistic raw search results for stub mode: three usable, two that must be skipped."""
    y = year or 2016
    return [
        {"name": f"{y} {make} {model} 1.6 5dr", "url": "https://www.autotrader.co.uk/car-details/stub-a",
         "content": f"{y} {make} {model}, 61,000 miles, full service history. £4,295"},
        {"name": f"{make} {model} {y}", "url": "https://www.gumtree.com/p/cars/stub-b",
         "content": f"Lovely {model}, {y}, 58,000 miles, 12 months MOT. £3,950"},
        {"name": f"{y} {make} {model} SE", "url": "https://www.motors.co.uk/car-stub-c",
         "content": f"{model} SE {y} 66,500 miles. Price £4,150"},
        {"name": f"Used {make} {model} for sale", "url": "https://www.autotrader.co.uk/cars/stub-list",
         "content": f"{model} from £2,995 ... {model} £5,495 ... {model} £3,750"},
        {"name": f"{make} {model} finance deals", "url": "https://example.com/finance",
         "content": "No price on this page."},
    ]


async def search_comparables(
    make: str,
    model: str,
    year: int,
    trim: str | None = None,
    fuel_type: str | None = None,
    engine_cc: int | None = None,
    mileage: int | None = None,
) -> tuple[str, list[dict]]:
    """
    Raw LinkUp search results for cars comparable to this one (cheapest tier).
    Returns (query, results). Parsing and every computation happen in
    services/comparables.py.
    """
    query = linkup_search.build_comparables_query(make, model, year, trim, fuel_type, engine_cc, mileage)
    if settings.linkup_stub:
        logger.info("[LINKUP] stub comparables for query=%r", query)
        return query, stub_comparable_results(make, model, year)
    return query, await linkup_search.search_comparables_raw(query)


async def search_parts_price(
    make: str,
    model: str,
    year: int,
    part_name: str,
) -> list[dict]:
    """
    Searches for current UK parts prices for a specific part and vehicle.

    Query format: "{make} {model} {year} {part_name} buy UK"
    Returns list of {supplier, price_pence, url, in_stock}.
    Returns empty list on failure — never crashes estimation.
    """
    logger.info("Searching parts price: %s %s %d %s", make, model, year, part_name)

    if settings.linkup_stub:
        key = part_name.lower()
        results = PARTS_STUB_RESULTS.get(key, PARTS_STUB_DEFAULT)
        logger.debug("Parts stub returning %d results for '%s'", len(results), part_name)
        return list(results)

    # Live LinkUp not yet implemented for structured parts search
    logger.warning("Live parts search not implemented — returning empty")
    return []
