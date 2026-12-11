"""
market_valuator.py

Estimates what a car will sell for once repaired.

Rules (TASK_041, TASK_042 W1):
- Comparables are ASKING prices of similar, roadworthy cars for sale — from eBay
  (Browse API, live listings) and LinkUp (raw search results, cheapest tier).
  Neither is a sold price, and nothing is ever computed by an external API.
- Every car has an EQUIVALENT (services/equivalents.py): make · model · variant ·
  engine · fuel · transmission · year. Comparables must match the subject's spec
  (fuel, engine ±10%, performance flag, variant code) and year ±1; with fewer than 5
  the rules widen (year ±2, then engine ±20%) and the step is recorded.
- The clean comparables of an equivalent are kept in valuation_index. A car whose
  equivalent has a row fresher than settings.valuation_index_days is valued from it
  with NO API calls; otherwise eBay + LinkUp are searched and the row is rebuilt.
- Still fewer than MIN_MATCHED after engine ±20%: the model's age/mileage curve
  (services/model_curve.py) from the snapshot + comparable_listings (last 90 days),
  computed per car at valuation time and never cached; when any guard fails the car
  keeps its thin value (and stays excluded as before).
  A row with fewer than MIN_MATCHED comparables is rebuilt next time, and a failed
  eBay search never writes a row.
- Each car is valued from the nearest-mileage comparables of its equivalent:
  median asking price × settings.ask_to_sale_factor. The widening step is chosen per
  car after its mileage filter (snapshot cars carry the narrowest step they match at).
- Confidence is measured from the pool size; one level lower when eBay and LinkUp
  disagree by more than 30%.
- LinkUp results are cached per make/model/year/mileage band (30 days; empty
  answers 7 days). Every roadworthy comparable is upserted into comparable_listings
  with its spec, so an eBay car's details are fetched once.
- The evidence (cars used, cars ignored and why, widening step) is stored on
  market_values and shown in the app.
- Never blocks the pipeline — always produces an estimate, even if zero/low.
"""
import logging
import uuid
from datetime import datetime, timedelta

from sqlalchemy import func, select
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
from app.models.valuation_index import ValuationIndex
from app.models.vehicle import Vehicle
from app.services.comparables import (
    MIN_MATCHED,
    Comparable,
    clean_for_index,
    domain_of,
    is_roadworthy_title,
    item_number,
    parse_linkup_results,
    source_label,
    value_from_snapshot,
)
from app.services.equivalents import (
    Spec,
    equivalent_key,
    make_aliases,
    spec_mismatch,
    spec_of,
    spec_of_vehicle,
)
from app.services.model_curve import CURVE_LOOKBACK_DAYS, CURVE_YEAR_RANGE, apply_model_curve
from app.services.search_service import search_comparables
from config import settings

logger = logging.getLogger(__name__)

# Trim values that are noise rather than signal in a search context — suppress from query
SUPPRESS_TRIM_IN_QUERY = {"unknown", "none", "", "base", "standard", "n/a", "na"}

LINKUP_CACHE_PREFIX = "comps:v2:"

# Detail fetches are skipped for comparables whose title already shows they can't match
# even at the widest step.
_WIDEST_YEAR = 2
_WIDEST_ENGINE = 0.20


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
        async with session.begin_nested():
            cached = (await session.execute(
                select(LinkupMarketValueCache).where(LinkupMarketValueCache.cache_key == key)
            )).scalar_one_or_none()
    except Exception:
        logger.error("[LINKUP] cache lookup failed for key=%s", key, exc_info=True)

    if cached is not None and cached.created_at + timedelta(days=cached.ttl_days) > datetime.utcnow():
        stored = (cached.raw_response_json or {}).get("comparables", [])
        logger.info("[LINKUP] cache HIT key=%s comparables=%d (no call)", key, len(stored))
        comps = [Comparable.from_dict(c) for c in stored]
        for c in comps:
            # Entries cached before TASK_042 carry no spec: read what the title shows.
            c.apply_spec(spec_of({}, c.title, make_hint=vehicle.make))
            c.origin = "linkup"
        return comps

    try:
        query, results = await search_comparables(
            make=vehicle.make, model=vehicle.model, year=vehicle.year, trim=vehicle.trim,
            fuel_type=vehicle.fuel_type, engine_cc=vehicle.engine_cc, mileage=vehicle.mileage,
        )
    except Exception:
        logger.error("[LINKUP] search failed for listing %s", listing_id, exc_info=True)
        return []

    comps = parse_linkup_results(results, vehicle.model, make=vehicle.make)
    logger.info(
        "[LINKUP] key=%s results=%d parsed_comparables=%d query=%r",
        key, len(results), len(comps), query,
    )

    ttl = settings.linkup_cache_days if comps else settings.linkup_empty_cache_days
    try:
        # Savepoint: a failed cache write must not abort the valuation's transaction
        async with session.begin_nested():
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


def _fill_from_row(c: Comparable, row: ComparableListing) -> None:
    c.year = c.year or row.year
    c.mileage = c.mileage or row.mileage
    c.engine_cc = c.engine_cc or row.engine_cc
    c.fuel = c.fuel or row.fuel
    c.transmission = c.transmission or row.transmission
    c.variant = c.variant or row.variant
    c.performance = bool(c.performance or row.performance)


async def _add_vehicle_details(
    session: AsyncSession,
    comps: list[Comparable],
    item_ids: dict[str, str],
    subject: Spec,
    make: str,
) -> set[str]:
    """
    Fill year, mileage and spec (engine, fuel, transmission, variant, performance) on
    eBay comparables — search results carry none of them. Known values come from
    comparable_listings first (no call); otherwise up to settings.comps_detail_fetch_max
    item-detail requests, for shortlisted comparables only: roadworthy title, title year
    within ±2 or unknown, and a title that doesn't already show a different spec.
    Returns the URLs whose details were fetched now.
    """
    fetched_urls: set[str] = set()
    urls = [c.url for c in comps]
    if not urls:
        return fetched_urls
    known: dict = {}
    try:
        async with session.begin_nested():
            known = {
                row.url: row for row in (await session.execute(
                    select(ComparableListing).where(ComparableListing.url.in_(urls))
                )).scalars().all()
            }
    except Exception:
        logger.error("[VALUATION] comparable_listings lookup failed — fetching details afresh", exc_info=True)
    adapter = get_sold_adapter()
    reused = 0
    for c in comps:
        c.origin = "ebay"
        title_spec = spec_of({}, c.title, make_hint=make)
        row = known.get(c.url)
        if row is not None and row.details_fetched_at is not None:
            _fill_from_row(c, row)
            c.apply_spec(title_spec)
            reused += 1
            continue
        shortlisted = (
            is_roadworthy_title(c.title)
            and not (subject.year and title_spec.year and abs(title_spec.year - subject.year) > _WIDEST_YEAR)
            and not spec_mismatch(subject, title_spec, _WIDEST_ENGINE)
        )
        if shortlisted and len(fetched_urls) < settings.comps_detail_fetch_max and item_ids.get(c.url):
            details = await adapter.fetch_comparable_details(item_ids[c.url])
            fetched_urls.add(c.url)
            if details:
                spec = spec_of(details, details.get("title") or c.title, make_hint=make)
                c.year = details.get("year") or c.year
                c.mileage = details.get("mileage")
                c.engine_cc, c.fuel, c.transmission = spec.engine_cc, spec.fuel, spec.transmission
                c.variant, c.performance = spec.variant, spec.performance
        elif row is not None:
            _fill_from_row(c, row)
            reused += 1
        c.apply_spec(title_spec)
    logger.info("[VALUATION] eBay comparables details: %d fetched, %d from comparable_listings",
                len(fetched_urls), reused)
    return fetched_urls


async def _upsert_comparables(
    session: AsyncSession,
    comps: list[Comparable],
    vehicle: Vehicle,
    fetched_urls: set[str],
) -> None:
    """Record comparables in comparable_listings (one row per URL), spec included."""
    now = datetime.utcnow()
    for c in comps:
        stmt = pg_insert(ComparableListing).values(
            id=uuid.uuid4(), url=c.url, source=c.source, title=c.title, price_pence=c.price_pence,
            year=c.year, mileage=c.mileage, make=vehicle.make, model=vehicle.model,
            engine_cc=c.engine_cc, fuel=c.fuel, transmission=c.transmission, variant=c.variant,
            performance=c.performance, details_fetched_at=now if c.url in fetched_urls else None,
            first_seen_at=now, seen_at=now,
        )
        ex = stmt.excluded
        stmt = stmt.on_conflict_do_update(
            index_elements=[ComparableListing.url],
            set_={
                "price_pence": c.price_pence, "title": c.title, "seen_at": now,
                "year": func.coalesce(ex.year, ComparableListing.year),
                "mileage": func.coalesce(ex.mileage, ComparableListing.mileage),
                "engine_cc": func.coalesce(ex.engine_cc, ComparableListing.engine_cc),
                "fuel": func.coalesce(ex.fuel, ComparableListing.fuel),
                "transmission": func.coalesce(ex.transmission, ComparableListing.transmission),
                "variant": func.coalesce(ex.variant, ComparableListing.variant),
                "performance": func.coalesce(ex.performance, ComparableListing.performance),
                "details_fetched_at": func.coalesce(ex.details_fetched_at, ComparableListing.details_fetched_at),
            },
        )
        await session.execute(stmt)


async def _fresh_index_row(session: AsyncSession, key: str) -> ValuationIndex | None:
    """
    The equivalent's index row if it holds at least MIN_MATCHED comparables and is fresher
    than valuation_index_days. A thinner row is rebuilt (a thin pool is never frozen for a month).
    """
    try:
        async with session.begin_nested():
            row = (await session.execute(
                select(ValuationIndex).where(ValuationIndex.equivalent_key == key)
            )).scalar_one_or_none()
    except Exception:
        logger.error("[VALUATION] index lookup failed for key=%s", key, exc_info=True)
        return None
    if row is None or (row.comp_count or 0) < MIN_MATCHED:
        return None
    if row.refreshed_at + timedelta(days=settings.valuation_index_days) <= datetime.utcnow():
        return None
    return row


async def _rebuild_index(
    session: AsyncSession,
    key: str,
    subject: Spec,
    listing: Listing | None,
    vehicle: Vehicle,
) -> tuple[list[dict], dict[str, int], str, datetime]:
    """
    Search eBay + LinkUp for the equivalent, clean at the widest step with each car tagged
    by the narrowest step it qualifies for (no mileage rule — the index serves every
    mileage), upsert comparables and the valuation_index row. When the eBay search fails
    the row is NOT written: this car is valued from what we have, and the next car of the
    equivalent searches again.
    Returns (snapshot, ignored incl. this car, widening step, refreshed_at).
    """
    make, model, year = vehicle.make, vehicle.model, vehicle.year
    ebay_failed = False
    try:
        ebay_raw = await get_sold_adapter().search_sold(make, model, year)
    except Exception:
        logger.error("[VALUATION] eBay comparables fetch failed for listing %s", vehicle.listing_id, exc_info=True)
        ebay_raw = []
        ebay_failed = True
    ebay_comps = [
        Comparable(title=r.title, price_pence=r.sold_price_pence, url=r.url,
                   source=domain_of(r.url) or "ebay.co.uk", year=r.year or None, mileage=r.mileage,
                   origin="ebay")
        for r in ebay_raw if r.sold_price_pence > 0 and r.url
    ]
    fetched_urls = await _add_vehicle_details(
        session, ebay_comps, {r.url: r.item_id for r in ebay_raw}, subject, make)
    linkup_comps = await _linkup_comparables(session, vehicle, vehicle.listing_id)

    self_num = item_number(listing.external_id if listing else None)
    cleaned = clean_for_index(
        ebay_comps, linkup_comps, subject=subject, self_item_number=self_num,
        self_url=listing.url if listing else None, year=year or None,
    )
    used = cleaned["comps"]
    snapshot = [c.as_dict() for c in used]
    ignored = cleaned["ignored"]
    index_ignored = {k: v for k, v in ignored.items() if k != "self"}
    prices = sorted(c.price_pence for c in used)
    median_ask = 0
    if prices:
        mid = len(prices) // 2
        median_ask = prices[mid] if len(prices) % 2 else (prices[mid - 1] + prices[mid]) // 2
    now = datetime.utcnow()
    ebay_used = sum(1 for c in used if c.origin == "ebay")
    logger.info(
        "[VALUATION] index REBUILD key=%s step=%s ebay=%d/%d linkup=%d/%d (matched at widest step/raw) "
        "ignored=%s%s",
        key, cleaned["step"], ebay_used, len(ebay_comps), len(used) - ebay_used,
        len(linkup_comps), ignored, " — eBay search FAILED, index row not written" if ebay_failed else "",
    )
    other_spec = [c for c in ebay_comps + linkup_comps
                  if is_roadworthy_title(c.title) and spec_mismatch(subject, c.spec(), _WIDEST_ENGINE)]
    if other_spec:
        logger.info("[VALUATION] key=%s different engine or version: %s", key, "; ".join(
            f"{c.title[:50]} ({c.variant or '?'}, {c.engine_cc or '?'}cc, {c.fuel or '?'}"
            f"{', performance' if c.performance else ''})" for c in other_spec[:10]))

    try:
        # Every roadworthy car we know anything about (not just the ones matched):
        # accurate data for other equivalents, and no repeat detail calls.
        to_store = {c.url: c for c in used}
        for c in ebay_comps + linkup_comps:
            known = c.year or c.mileage or c.engine_cc or c.variant or c.performance or c.url in fetched_urls
            if known and is_roadworthy_title(c.title) and not (self_num and self_num in c.url):
                to_store.setdefault(c.url, c)
        async with session.begin_nested():
            await _upsert_comparables(session, list(to_store.values()), vehicle, fetched_urls)
    except Exception:
        logger.error("[VALUATION] comparable_listings upsert failed for key=%s", key, exc_info=True)

    if ebay_failed:
        return snapshot, ignored, cleaned["step"], now
    values = dict(
        make=subject.make, model=subject.model, year=subject.year, spec_json=subject.as_dict(),
        comparables_json=snapshot, ignored_json=index_ignored, median_asking_pence=median_ask,
        widening_step=cleaned["step"], comp_count=len(used), refreshed_at=now,
    )
    try:
        stmt = pg_insert(ValuationIndex).values(id=uuid.uuid4(), equivalent_key=key, **values)
        async with session.begin_nested():
            await session.execute(stmt.on_conflict_do_update(index_elements=[ValuationIndex.equivalent_key],
                                                             set_=values))
    except Exception:
        logger.error("[VALUATION] valuation_index upsert failed for key=%s", key, exc_info=True)
    return snapshot, ignored, cleaned["step"], now


async def _curve_candidates(
    session: AsyncSession,
    subject: Spec,
    vehicle: Vehicle,
    snapshot: list[dict],
) -> list[tuple[Comparable, str | None, str | None]]:
    """
    Candidates for the model curve (services/model_curve.py), as (comparable, make, model):
    the equivalent's snapshot first (searched by this car's make + model), then
    comparable_listings rows of the same make seen within CURVE_LOOKBACK_DAYS with year
    (subject ±CURVE_YEAR_RANGE) and mileage known, ordered by URL. No API calls.
    Both the HIT and REBUILD paths call this at valuation time — a REBUILD has already
    upserted its eBay + LinkUp results into comparable_listings — so both see the same pool.
    """
    candidates = [(Comparable.from_dict(d), vehicle.make, vehicle.model) for d in snapshot]
    aliases = make_aliases(subject.make)
    if not aliases or not subject.year:
        return candidates
    since = datetime.utcnow() - timedelta(days=CURVE_LOOKBACK_DAYS)
    try:
        async with session.begin_nested():
            rows = (await session.execute(
                select(ComparableListing).where(
                    func.lower(ComparableListing.make).in_(sorted(aliases)),
                    ComparableListing.seen_at >= since,
                    ComparableListing.year.between(subject.year - CURVE_YEAR_RANGE,
                                                   subject.year + CURVE_YEAR_RANGE),
                    ComparableListing.mileage.is_not(None),
                    ComparableListing.price_pence > 0,
                ).order_by(ComparableListing.url)
            )).scalars().all()
    except Exception:
        logger.error("[VALUATION] comparable_listings curve lookup failed", exc_info=True)
        return candidates
    for row in rows:
        c = Comparable(title=row.title, price_pence=row.price_pence, url=row.url, source=row.source,
                       year=row.year, mileage=row.mileage, engine_cc=row.engine_cc, fuel=row.fuel,
                       transmission=row.transmission, variant=row.variant, performance=bool(row.performance))
        c.origin = "ebay" if source_label(row.source) == "eBay" else "linkup"
        c.apply_spec(spec_of({}, row.title, make_hint=row.make))
        candidates.append((c, row.make, row.model))
    return candidates


async def estimate_market_value(
    session: AsyncSession,
    listing_id: uuid.UUID,
    bus: EventBus,
) -> None:
    """
    1. Load listing + vehicle (+ write-off category for the record); work out its equivalent
    2. valuation_index row fresh → use its comparables (no API calls);
       else search eBay + LinkUp, clean with widening, rebuild the row
    3. Nearest-mileage comparables of the equivalent → one value + evidence
    4. Store MarketValue, emit MARKET_VALUE_ESTIMATED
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

    subject = spec_of_vehicle(vehicle, listing.title if listing else "")
    key = equivalent_key(subject)

    row = await _fresh_index_row(session, key)
    if row is not None:
        snapshot, ignored = row.comparables_json or [], dict(row.ignored_json or {})
        step, refreshed_at, from_index = row.widening_step, row.refreshed_at, True
        logger.info("[VALUATION] index HIT key=%s comparables=%d step=%s refreshed=%s (no API calls)",
                    key, row.comp_count, step, refreshed_at.date())
    else:
        snapshot, ignored, step, refreshed_at = await _rebuild_index(session, key, subject, listing, vehicle)
        from_index = False

    result = value_from_snapshot(
        snapshot, ignored,
        mileage=vehicle.mileage,
        self_item_number=item_number(listing.external_id if listing else None),
        self_url=listing.url if listing else None,
        factor=settings.ask_to_sale_factor,
        max_n=settings.valuation_nearest_max,
        extra_evidence={
            "equivalent_key": key,
            "spec": subject.as_dict(),
            "from_index": from_index,
            "index_refreshed_at": refreshed_at.isoformat() if refreshed_at else None,
        },
        stored_step=step,
    )
    if result["comp_count"] < MIN_MATCHED:
        # Last widening step: the model's age/mileage curve. Never cached in valuation_index
        # (it depends on this car's own year and mileage); a rejected curve leaves `result`.
        result = apply_model_curve(
            result, subject, vehicle.mileage,
            await _curve_candidates(session, subject, vehicle, snapshot),
            self_item_number=item_number(listing.external_id if listing else None),
            self_url=listing.url if listing else None,
            factor=settings.ask_to_sale_factor, key=key,
            extra_evidence={k: result["evidence"].get(k) for k in
                            ("equivalent_key", "spec", "from_index", "index_refreshed_at")},
        )
    step = result["step"]   # the step actually used for this car's mileage
    linkup_used = sum(1 for c in result["evidence"]["used"] if c.get("origin") == "linkup")

    logger.info(
        "[VALUATION] listing=%s key=%s step=%s from_index=%s used=%d (linkup %d) median_ask=£%d value=£%d "
        "confidence=%s disagree=%s ignored=%s",
        listing_id, key, step, from_index, result["comp_count"], linkup_used,
        result["evidence"]["median_asking_pence"] // 100, result["median_value_pence"] // 100,
        result["confidence"], result["disagree"], result["evidence"]["ignored"],
    )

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
