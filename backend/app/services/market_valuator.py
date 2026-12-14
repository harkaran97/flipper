"""
market_valuator.py

Estimates what a car will sell for once repaired.

Rules (TASK_041, TASK_042 W1, vehicle identity):
- Every car — the subject and each comparable — carries a VehicleIdentity
  (services/vehicle_identity via services/equivalents.py). The subject is decoded
  from its listing title with the Vehicle fields as specifics; each comparable from
  its title plus its eBay item specifics / stored spec columns. Comparables loaded
  from valuation_index, the LinkUp cache, comparable_listings or sold_observations are
  RE-DECODED every time: stored variant / performance flags are never trusted.
- vehicle_identity.compare grades every comparable exact / close / loose / reject; a
  valuation uses exact matches and widens to close, then loose, while fewer than 5
  remain after the ±40% mileage pick and the 0.6×–1.6× outlier band; the tier is
  evidence["widening_step"]. Rejected cars are "ignored" with a plain-English reason.
- Comparables are ASKING prices from eBay (Browse API, live listings; a performance
  model's badge is added to the search so its 200 results are relevant) and LinkUp
  (raw search results, cheapest tier).
- Sold evidence: sold_observations (services/sold_tracker.py, built daily from
  comparable_listings) plus eBay Marketplace Insights sales when enabled, matched to
  the subject exactly like asking comparables and pooled with them by
  pick_price_basis() → evidence["price_basis"] "sold" / "mixed" / "asking". With no
  matched sale the value is the median asking price × settings.ask_to_sale_factor.
- The clean comparables of an equivalent (key "v3|" + identity_key + "|" + year) are
  kept in valuation_index. A row fresher than settings.valuation_index_days with ≥ 5
  comparables values the car with NO API calls; otherwise eBay + LinkUp are searched
  and the row is rebuilt. A failed eBay search never writes a row.
- Still fewer than MIN_MATCHED after loose: the model's age/mileage curve
  (services/model_curve.py) from the snapshot + comparable_listings (last 90 days),
  computed per car at valuation time and never cached; when any guard fails the car
  keeps its thin value.
- Confidence is measured from the pool size; one level lower when eBay and LinkUp
  disagree by more than 30%.
- LinkUp results are cached per make/model/year/mileage band (30 days; empty
  answers 7 days). Every roadworthy comparable is upserted into comparable_listings
  with its spec, so an eBay car's details are fetched once.
- The evidence (cars used, cars ignored and why, tier, price basis) is stored on
  market_values and shown in the app.
- Never blocks the pipeline — always produces an estimate, even if zero/low.
"""
import logging
import uuid
from datetime import datetime, timedelta, timezone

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
    identify,
    is_roadworthy_title,
    item_number,
    parse_linkup_results,
    source_label,
    value_from_snapshot,
)
from app.services.equivalents import (
    Spec,
    catalogue_names,
    display_names,
    equivalent_key,
    make_aliases,
    spec_identity,
    spec_of_vehicle,
)
from app.services.model_curve import CURVE_LOOKBACK_DAYS, CURVE_YEAR_RANGE, apply_model_curve
from app.services.search_service import search_comparables
from app.services.sold_tracker import fetch_sold_observations, load_observations
from app.services.vehicle_identity import compare
from config import settings

logger = logging.getLogger(__name__)

# Trim values that are noise rather than signal in a search context — suppress from query
SUPPRESS_TRIM_IN_QUERY = {"unknown", "none", "", "base", "standard", "n/a", "na"}

LINKUP_CACHE_PREFIX = "comps:v2:"


def _utc_naive(dt: datetime) -> datetime:
    """A DB timestamp as naive UTC: production has some TIMESTAMPTZ columns (aware) and
    some TIMESTAMP ones (naive); comparing the two raised in every LinkUp cache hit."""
    if dt is not None and dt.tzinfo is not None:
        return dt.astimezone(timezone.utc).replace(tzinfo=None)
    return dt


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


def search_keywords(subject: Spec, model: str | None) -> str | None:
    """
    Extra eBay search words for a performance model: "Golf R", "1 Series M135i", so the
    200 results of a Make/Model search are the right car. None for ordinary trims.
    """
    if not subject.perf_badge or not model or model.lower() == "unknown":
        return None
    _gen, badge = display_names(spec_identity(subject))
    badge = badge or subject.perf_badge
    if badge.lower() in model.lower().split():
        return model
    return f"{model} {badge}"


async def _search_ebay(adapter, make: str, model: str, year: int, keywords: str | None):
    """adapter.search_sold, with the performance keywords when the adapter takes them."""
    if keywords and getattr(adapter, "supports_keywords", False):
        return await adapter.search_sold(make, model, year, keywords=keywords)
    return await adapter.search_sold(make, model, year)


async def _sold_evidence(session: AsyncSession, vehicle: Vehicle) -> list:
    """
    Sold evidence for this car's make + model: sold_observations (sold / probably sold,
    last 180 days) plus, when settings.ebay_insights_enabled, live Marketplace Insights
    sales. One per URL; [] on failure. Matched to the subject by comparables.
    """
    out: dict = {}
    try:
        for obs in await load_observations(session, vehicle.make, vehicle.model):
            out.setdefault(obs.url, obs)
        if settings.ebay_insights_enabled:
            for obs in await fetch_sold_observations(vehicle.make, vehicle.model):
                out[obs.url] = obs
    except Exception:
        logger.error("[VALUATION] sold evidence lookup failed for listing %s", vehicle.listing_id, exc_info=True)
    return list(out.values())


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

    if cached is not None and _utc_naive(cached.created_at) + timedelta(days=cached.ttl_days) > datetime.utcnow():
        stored = (cached.raw_response_json or {}).get("comparables", [])
        logger.info("[LINKUP] cache HIT key=%s comparables=%d (no call)", key, len(stored))
        comps = [Comparable.from_dict(c) for c in stored]
        for c in comps:
            c.origin = "linkup"   # identities are re-decoded from the title when matched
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
    """Stored facts (never the stored variant / performance flags, which are re-decoded)."""
    c.year = c.year or row.year
    c.mileage = c.mileage or row.mileage
    c.engine_cc = c.engine_cc or row.engine_cc
    c.fuel = c.fuel or row.fuel
    c.transmission = c.transmission or row.transmission


async def _add_vehicle_details(
    session: AsyncSession,
    comps: list[Comparable],
    item_ids: dict[str, str],
    subject: Spec,
    make: str,
) -> set[str]:
    """
    Decode every eBay comparable and fill year, mileage and spec — search results carry
    none of them. Known values come from comparable_listings first (no call); otherwise
    up to settings.comps_detail_fetch_max item-detail requests, for shortlisted
    comparables only: a roadworthy title that vehicle_identity.compare doesn't already
    reject (a Golf R title is never detail-fetched for a Golf GT). A fetched car is
    re-decoded with its item specifics (eBay's Model text often carries the version).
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
    subj = spec_identity(subject)
    reused = 0
    for c in comps:
        c.origin = "ebay"
        row = known.get(c.url)
        if row is not None and row.details_fetched_at is not None:
            _fill_from_row(c, row)
            identify(c, make)
            reused += 1
            continue
        ident = identify(c, make)
        shortlisted = is_roadworthy_title(c.title) and compare(subj, ident).tier != "reject"
        if shortlisted and len(fetched_urls) < settings.comps_detail_fetch_max and item_ids.get(c.url):
            details = await adapter.fetch_comparable_details(item_ids[c.url])
            fetched_urls.add(c.url)
            if details:
                c.year = details.get("year") or c.year
                c.mileage = details.get("mileage")
                c.engine_cc = details.get("engine_cc") or c.engine_cc
                c.fuel = details.get("fuel_type") or c.fuel
                c.transmission = details.get("transmission") or c.transmission
                extra = {k: v for k, v in (("make", details.get("make")), ("model", details.get("model"))) if v}
                identify(c, make, extra)
        elif row is not None:
            _fill_from_row(c, row)
            identify(c, make)
            reused += 1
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
    if _utc_naive(row.refreshed_at) + timedelta(days=settings.valuation_index_days) <= datetime.utcnow():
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
    Search eBay + LinkUp for the equivalent, keep every comparable vehicle_identity
    doesn't reject (no mileage rule — the index serves every mileage), upsert
    comparables and the valuation_index row. When the eBay search fails
    the row is NOT written: this car is valued from what we have, and the next car of the
    equivalent searches again.
    Returns (snapshot, ignored incl. this car, widening step, refreshed_at).
    """
    year = vehicle.year
    # Search by the decoded catalogue names: the AI-filled Vehicle.model is often free text
    # ("CLIO TECHNO 1.6 HYBRID AUTOMATIC") that eBay's Model aspect silently ignores,
    # which returned 200 unrelated cars.
    cat_make, cat_model = catalogue_names(spec_identity(subject))
    make, model = cat_make or vehicle.make, cat_model or vehicle.model
    ebay_failed = False
    keywords = search_keywords(subject, model)
    try:
        ebay_raw = await _search_ebay(get_sold_adapter(), make, model, year, keywords)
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
        self_url=listing.url if listing else None, make_hint=make, reidentify=False,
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
        "[VALUATION] index REBUILD key=%s step=%s ebay=%d/%d linkup=%d/%d (usable/raw) query=%r "
        "ignored=%s%s",
        key, cleaned["step"], ebay_used, len(ebay_comps), len(used) - ebay_used,
        len(linkup_comps), keywords, ignored,
        " — eBay search FAILED, index row not written" if ebay_failed else "",
    )
    if cleaned["rejected"]:
        logger.info("[VALUATION] key=%s not the same car: %s", key, "; ".join(
            f"{c.title[:50]} ({reason})" for c, reason in cleaned["rejected"][:12]))

    try:
        # Every roadworthy car we know anything about (not just the ones matched):
        # accurate data for other equivalents, and no repeat detail calls.
        to_store = {c.url: c for c in used}
        for c in ebay_comps + linkup_comps:
            known = c.year or c.mileage or c.engine_cc or c.url in fetched_urls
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
    (subject ±CURVE_YEAR_RANGE) and mileage known, ordered by URL. No API calls. Every
    candidate is re-decoded and matched by model_curve.curve_pool.
    Both the HIT and REBUILD paths call this at valuation time — a REBUILD has already
    upserted its eBay + LinkUp results into comparable_listings — so both see the same pool.
    """
    candidates = [(Comparable.from_dict(d), vehicle.make, vehicle.model) for d in snapshot]
    aliases = make_aliases(vehicle.make) | make_aliases(subject.make)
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
        # Stored variant / performance flags are not carried: model_curve re-decodes the title.
        c = Comparable(title=row.title, price_pence=row.price_pence, url=row.url, source=row.source,
                       year=row.year, mileage=row.mileage, engine_cc=row.engine_cc, fuel=row.fuel,
                       transmission=row.transmission)
        c.origin = "ebay" if source_label(row.source) == "eBay" else "linkup"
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
       else search eBay + LinkUp, match, rebuild the row
    3. Re-decode + match the comparables and sold evidence, tightest tier with enough
       nearest-mileage cars → one value (sold / mixed / asking basis) + evidence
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
    self_num = item_number(listing.external_id if listing else None)
    self_url = listing.url if listing else None

    row = await _fresh_index_row(session, key)
    if row is not None:
        snapshot, ignored = row.comparables_json or [], dict(row.ignored_json or {})
        refreshed_at, from_index = row.refreshed_at, True
        logger.info("[VALUATION] index HIT key=%s comparables=%d step=%s refreshed=%s (no API calls)",
                    key, row.comp_count, row.widening_step, refreshed_at.date())
    else:
        snapshot, ignored, _step, refreshed_at = await _rebuild_index(session, key, subject, listing, vehicle)
        from_index = False

    sold = await _sold_evidence(session, vehicle)
    gen_name, trim_name = display_names(spec_identity(subject))
    identity_evidence = {
        "equivalent_key": key,
        "spec": subject.as_dict(),
        "identity": {"generation": gen_name, "trim": trim_name,
                     "generation_slug": subject.generation, "trim_slug": subject.trim,
                     "perf_badge": subject.perf_badge},
        "from_index": from_index,
        "index_refreshed_at": refreshed_at.isoformat() if refreshed_at else None,
    }
    result = value_from_snapshot(
        snapshot, ignored,
        subject=subject,
        mileage=vehicle.mileage,
        self_item_number=self_num,
        self_url=self_url,
        factor=settings.ask_to_sale_factor,
        max_n=settings.valuation_nearest_max,
        make_hint=vehicle.make,
        extra_evidence=identity_evidence,
        sold=sold,
        min_sold=settings.sold_basis_min_sold,
        delisted_factor=settings.delisted_to_sale_factor,
    )
    if result["comp_count"] < MIN_MATCHED:
        # Last widening step: the model's age/mileage curve. Never cached in valuation_index
        # (it depends on this car's own year and mileage); a rejected curve leaves `result`.
        result = apply_model_curve(
            result, subject, vehicle.mileage,
            await _curve_candidates(session, subject, vehicle, snapshot),
            self_item_number=self_num, self_url=self_url,
            factor=settings.ask_to_sale_factor, key=key, extra_evidence=identity_evidence,
        )
    step = result["step"]   # the tier actually used for this car's mileage
    evidence = result["evidence"]
    linkup_used = sum(1 for c in evidence["used"] if c.get("origin") == "linkup")

    logger.info(
        "[VALUATION] listing=%s key=%s step=%s basis=%s from_index=%s used=%d (linkup %d, sold %d) "
        "median_ask=£%d value=£%d confidence=%s disagree=%s ignored=%s",
        listing_id, key, step, evidence.get("price_basis", "asking"), from_index, result["comp_count"],
        linkup_used, evidence.get("sold_count", 0), evidence["median_asking_pence"] // 100,
        result["median_value_pence"] // 100, result["confidence"], result["disagree"], evidence["ignored"],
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
        sold_comp_urls=[c["url"] for c in evidence["used"]],
        comparables_json=evidence,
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
