"""
market_valuator.py

Estimates what a car will sell for once repaired.

Rules (TASK_041):
- Comparables are ASKING prices of similar, roadworthy cars for sale — from eBay
  (Browse API, live listings) and LinkUp (raw search results, cheapest tier).
  Neither is a sold price, and nothing is ever computed by an external API.
- Both sources go through the same cleaning (services/comparables.py): the car
  itself, spares/repair/damaged titles, a different year or mileage, and price
  outliers are dropped.
- Value = median asking price of the pool × settings.ask_to_sale_factor.
- Confidence is measured from the pool size; one level lower when eBay and LinkUp
  disagree by more than 30%.
- LinkUp results are cached per make/model/year/mileage band (30 days; empty
  answers 7 days). Every clean comparable is upserted into comparable_listings.
- The evidence (cars used, cars ignored and why) is stored on market_values and
  shown in the app.
- Never blocks the pipeline — always produces an estimate, even if zero/low.
"""
import logging
import uuid
from datetime import datetime, timedelta

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.adapters.ebay.stub import EbayStubAdapter
from app.adapters.linkup.search import mileage_band
from app.events.bus import EventBus
from app.events.types import Event, EventType
from app.models.comparable_listing import ComparableListing
from app.models.enums import WriteOffCategory
from app.models.exterior_condition import ExteriorCondition
from app.models.linkup_market_value_cache import LinkupMarketValueCache
from app.models.listing import Listing
from app.models.market_value import MarketValue
from app.models.vehicle import Vehicle
from app.services.comparables import (
    Comparable,
    clean_comparables,
    combine_valuation,
    domain_of,
    is_roadworthy_title,
    item_number,
    parse_linkup_results,
)
from app.services.search_service import search_comparables
from config import settings

logger = logging.getLogger(__name__)

# Trim values that are noise rather than signal in a search context — suppress from query
SUPPRESS_TRIM_IN_QUERY = {"unknown", "none", "", "base", "standard", "n/a", "na"}

LINKUP_CACHE_PREFIX = "comps:v2:"


def get_sold_adapter():
    """Returns stub or live eBay comparables adapter based on config."""
    if settings.ebay_stub:
        return EbayStubAdapter()
    from app.adapters.ebay.sold import EbaySoldAdapter
    return EbaySoldAdapter()


def build_vehicle_query(
    make: str,
    model: str,
    year: int,
    trim: str = None,
    fuel_type: str = None,
    engine_cc: int = None,
) -> str:
    """
    Clean vehicle description, used to decide whether there is enough vehicle data
    to value the car at all. Omits Unknown/None/0 values; deduplicates make from model.
    """
    parts = []
    clean_make = make.strip() if make and make.lower() != "unknown" else None
    clean_model = model.strip() if model and model.lower() != "unknown" else None

    if clean_make:
        parts.append(clean_make)

    if clean_model:
        make_lower = clean_make.lower() if clean_make else ""
        model_lower = clean_model.lower()
        if not make_lower or (not model_lower.startswith(make_lower) and make_lower not in model_lower):
            parts.append(clean_model)
        elif clean_make:
            parts[-1] = clean_model

    if trim and trim.lower().strip() not in SUPPRESS_TRIM_IN_QUERY:
        parts.append(trim)

    if fuel_type and fuel_type.lower() not in ("unknown", "none", ""):
        parts.append(fuel_type)

    if engine_cc and engine_cc > 0:
        parts.append(f"{round(engine_cc / 1000, 1)}")

    if year and year > 2000:
        parts.append(str(year))
    return " ".join(parts)


def linkup_cache_key(make: str, model: str, year: int, mileage: int | None) -> str:
    band = mileage_band(mileage) or 0
    return f"{LINKUP_CACHE_PREFIX}{make}_{model}_{year}_{band}".lower()


async def _linkup_comparables(
    session: AsyncSession,
    vehicle: Vehicle,
    listing_id: uuid.UUID,
) -> list[Comparable]:
    """
    LinkUp comparables for this car, cache-first. Cached per make/model/year/mileage
    band: settings.linkup_cache_days for results, linkup_empty_cache_days for empty
    answers — a key is never paid for twice inside its TTL.
    """
    key = linkup_cache_key(vehicle.make, vehicle.model, vehicle.year, vehicle.mileage)
    cached = None
    try:
        cached = (await session.execute(
            select(LinkupMarketValueCache).where(LinkupMarketValueCache.cache_key == key)
        )).scalar_one_or_none()
    except Exception:
        logger.error("[LINKUP] cache lookup failed for key=%s", key, exc_info=True)

    if cached is not None and cached.created_at + timedelta(days=cached.ttl_days) > datetime.utcnow():
        stored = (cached.raw_response_json or {}).get("comparables", [])
        logger.info("[LINKUP] cache HIT key=%s comparables=%d (no call)", key, len(stored))
        return [Comparable(**{k: v for k, v in c.items() if k != "source_label"}) for c in stored]

    try:
        query, results = await search_comparables(
            make=vehicle.make, model=vehicle.model, year=vehicle.year, trim=vehicle.trim,
            fuel_type=vehicle.fuel_type, engine_cc=vehicle.engine_cc, mileage=vehicle.mileage,
        )
    except Exception:
        logger.error("[LINKUP] search failed for listing %s", listing_id, exc_info=True)
        return []

    comps = parse_linkup_results(results, vehicle.model)
    logger.info(
        "[LINKUP] key=%s results=%d parsed_comparables=%d query=%r",
        key, len(results), len(comps), query,
    )

    ttl = settings.linkup_cache_days if comps else settings.linkup_empty_cache_days
    try:
        if cached is not None:
            await session.delete(cached)
            await session.flush()
        session.add(LinkupMarketValueCache(
            cache_key=key,
            # Legacy columns from the old structured-answer cache; unused now.
            median_sold_price_gbp=0.0, price_range_low_gbp=0.0, price_range_high_gbp=0.0,
            sample_count=len(comps),
            raw_response_json={"query": query, "raw_count": len(results),
                               "comparables": [c.as_dict() for c in comps]},
            ttl_days=ttl,
        ))
        await session.flush()
    except Exception:
        logger.error("[LINKUP] cache write failed for key=%s", key, exc_info=True)
    return comps


async def _add_vehicle_details(
    session: AsyncSession,
    comps: list[Comparable],
    item_ids: dict[str, str],
    year: int,
) -> None:
    """
    Fill year and mileage on eBay comparables (search results carry neither).
    Known values come from comparable_listings first (no call); otherwise up to
    settings.comps_detail_fetch_max item-detail requests, for the shortlisted
    comparables only: roadworthy title, and title year within ±1 or unknown.
    """
    urls = [c.url for c in comps]
    if not urls:
        return
    known = {
        row.url: row for row in (await session.execute(
            select(ComparableListing).where(ComparableListing.url.in_(urls))
        )).scalars().all()
    }
    adapter = get_sold_adapter()
    fetched = 0
    for c in comps:
        row = known.get(c.url)
        if row is not None and (row.year or row.mileage):
            c.year = c.year or row.year
            c.mileage = c.mileage or row.mileage
            continue
        if c.mileage is not None or not is_roadworthy_title(c.title):
            continue
        if year and c.year and abs(c.year - year) > 1:
            continue
        if fetched >= settings.comps_detail_fetch_max or not item_ids.get(c.url):
            continue
        detail_year, detail_mileage = await adapter.fetch_vehicle_details(item_ids[c.url])
        fetched += 1
        c.year = detail_year or c.year
        c.mileage = detail_mileage
    logger.info("[VALUATION] eBay comparables details: %d fetched, %d from comparable_listings", fetched,
                sum(1 for c in comps if c.url in known))


async def _upsert_comparables(session: AsyncSession, comps: list[Comparable], vehicle: Vehicle) -> None:
    """Record every clean comparable in comparable_listings (one row per URL)."""
    now = datetime.utcnow()
    for c in comps:
        stmt = pg_insert(ComparableListing).values(
            id=uuid.uuid4(), url=c.url, source=c.source, title=c.title, price_pence=c.price_pence,
            year=c.year, mileage=c.mileage, make=vehicle.make, model=vehicle.model,
            first_seen_at=now, seen_at=now,
        ).on_conflict_do_update(
            index_elements=[ComparableListing.url],
            set_={"price_pence": c.price_pence, "title": c.title, "seen_at": now},
        )
        await session.execute(stmt)


def _merge_ignored(*dicts: dict[str, int]) -> dict[str, int]:
    out: dict[str, int] = {}
    for d in dicts:
        for k, v in d.items():
            out[k] = out.get(k, 0) + v
    return out


async def estimate_market_value(
    session: AsyncSession,
    listing_id: uuid.UUID,
    bus: EventBus,
) -> None:
    """
    1. Load listing + vehicle (+ write-off category for the record)
    2. eBay comparables (asking prices) and LinkUp comparables (cache-first)
    3. Clean both with the same rules; combine into one value + evidence
    4. Upsert comparables, store MarketValue, emit MARKET_VALUE_ESTIMATED
    """
    listing = (await session.execute(select(Listing).where(Listing.id == listing_id))).scalar_one_or_none()
    vehicle = (await session.execute(select(Vehicle).where(Vehicle.listing_id == listing_id))).scalar_one_or_none()

    make = vehicle.make if vehicle else "Unknown"
    model = vehicle.model if vehicle else "Unknown"
    year = vehicle.year if vehicle else 0

    ext_condition = (await session.execute(
        select(ExteriorCondition).where(ExteriorCondition.listing_id == listing_id)
    )).scalar_one_or_none()
    write_off_str = ext_condition.write_off_category if ext_condition else WriteOffCategory.CLEAN.value
    try:
        write_off_category = WriteOffCategory(write_off_str)
    except ValueError:
        write_off_category = WriteOffCategory.CLEAN

    if vehicle is None or not build_vehicle_query(make, model, year, vehicle.trim, vehicle.fuel_type, vehicle.engine_cc):
        logger.warning("[VALUATION] Skipping market value — insufficient vehicle data for listing %s", listing_id)
        return

    # 2a. eBay comparables (asking prices of cars for sale)
    try:
        ebay_raw = await get_sold_adapter().search_sold(make, model, year)
    except Exception:
        logger.error("[VALUATION] eBay comparables fetch failed for listing %s", listing_id, exc_info=True)
        ebay_raw = []
    ebay_comps = [
        Comparable(title=r.title, price_pence=r.sold_price_pence, url=r.url,
                   source=domain_of(r.url) or "ebay.co.uk", year=r.year or None, mileage=r.mileage)
        for r in ebay_raw if r.sold_price_pence > 0 and r.url
    ]
    await _add_vehicle_details(session, ebay_comps, {r.url: r.item_id for r in ebay_raw}, year)

    # 2b. LinkUp comparables (cheapest tier, cached per model)
    linkup_comps = await _linkup_comparables(session, vehicle, listing_id)

    # 3. Same cleaning for both sources, then one value
    clean_kwargs = dict(
        self_item_number=item_number(listing.external_id if listing else None),
        self_url=listing.url if listing else None,
        year=year or None,
        mileage=vehicle.mileage,
    )
    ebay_used, ebay_ignored = clean_comparables(ebay_comps, **clean_kwargs)
    linkup_used, linkup_ignored = clean_comparables(linkup_comps, **clean_kwargs)
    result = combine_valuation(
        ebay_used, linkup_used, _merge_ignored(ebay_ignored, linkup_ignored), settings.ask_to_sale_factor,
    )

    logger.info(
        "[VALUATION] listing=%s ebay=%d/%d linkup=%d/%d (used/raw) median_ask=£%d value=£%d "
        "confidence=%s disagree=%s ignored=%s",
        listing_id, len(ebay_used), len(ebay_comps), len(linkup_used), len(linkup_comps),
        result["evidence"]["median_asking_pence"] // 100, result["median_value_pence"] // 100,
        result["confidence"], result["disagree"], result["evidence"]["ignored"],
    )

    # 4. Persist
    try:
        # Every roadworthy car we know the year or mileage of (not just the ones used
        # for this valuation) — accurate data for other years, and no repeat detail calls.
        self_num = clean_kwargs["self_item_number"]
        to_store = {c.url: c for c in ebay_used + linkup_used}
        for c in ebay_comps + linkup_comps:
            if (c.year or c.mileage) and is_roadworthy_title(c.title) and not (self_num and self_num in c.url):
                to_store.setdefault(c.url, c)
        await _upsert_comparables(session, list(to_store.values()), vehicle)
    except Exception:
        logger.error("[VALUATION] comparable_listings upsert failed for listing %s", listing_id, exc_info=True)

    existing = (await session.execute(
        select(MarketValue).where(MarketValue.listing_id == listing_id)
    )).scalar_one_or_none()
    if existing is not None:
        await session.delete(existing)
        await session.flush()

    market_value = MarketValue(
        listing_id=listing_id,
        write_off_category=write_off_category.value,
        comp_count=result["comp_count"],
        median_value_pence=result["median_value_pence"],
        low_value_pence=result["low_value_pence"],
        high_value_pence=result["high_value_pence"],
        source=result["source"],
        confidence=result["confidence"],
        linkup_fallback_used=bool(linkup_used),
        sold_comp_urls=[c["url"] for c in result["evidence"]["used"]],
        comparables_json=result["evidence"],
    )
    session.add(market_value)
    await session.commit()

    await bus.emit(Event(
        type=EventType.MARKET_VALUE_ESTIMATED,
        payload={
            "listing_id": str(listing_id),
            "median_value_pence": market_value.median_value_pence,
            "comp_count": market_value.comp_count,
            "confidence": market_value.confidence,
            "write_off_category": market_value.write_off_category,
            "linkup_fallback_used": market_value.linkup_fallback_used,
        },
    ))
