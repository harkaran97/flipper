"""
repair_estimator.py

Produces repair estimates for a listing.

Logic:
1. Load detected faults for this listing
2. For each fault:
   a. Check fault_cache for a valid TTL entry keyed by
      {make}_{model}_{year_band}_{fault_type} — use cached costs on hit
   b. On miss: look up fault_parts, call PartsPricingService
      (cache-first, multi-source, TTL 24h), write result to fault_cache
   c. Use cheapest_pence for repair_cost_min, median for repair_cost_max
   d. non_start_unknown: expected cost of its likely causes
      (fault_taxonomy.expected_non_start_cost), explanation states the basis
3. Look up labour_days from cars_common_problems (override)
   or common_problems (default)
4. Sum total man days
5. Store RepairEstimate
6. Emit REPAIR_ESTIMATED

No invented costs (TASK_042 W2): a fault outside the canonical taxonomy, or one
with no parts list, no seeded cost and no parts price, is unpriced
(unpriced_fault_types → has_unpriced_faults) and logged — never a placeholder.
"""
import logging
import uuid
from datetime import datetime, timedelta

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.seed_data import NON_START_PRIORS
from app.events.bus import EventBus
from app.events.types import Event, EventType
from app.models.car import Car
from app.models.cars_common_problems import CarsCommonProblem
from app.models.common_problem import CommonProblem
from app.models.fault import DetectedFault, FaultCache
from app.models.fault_part import FaultPart
from app.models.listing import Listing
from app.models.repair_estimate import RepairEstimate
from app.models.enums import CommonProblemSource
from app.models.vehicle import Vehicle
from app.services.fault_taxonomy import (
    CANONICAL_FAULT_TYPES,
    NON_START_UNKNOWN,
    NonStartEstimate,
    expected_non_start_cost,
)
from app.services.parts_pricing import PartsPricingService
from config import settings

logger = logging.getLogger(__name__)


_parts_pricing_service = PartsPricingService()

_FAULT_CACHE_TTL_DAYS = 1


def _fault_cache_key(make: str, model: str, year: int, fault_type: str) -> str:
    """Builds fault_cache key: v2_{make}_{model}_{year}_{fault_type}.

    v2 (TASK_042): entries written before the "every main part priced" rule could
    hold an engine job priced as its oil and filters — never reuse them.
    """
    return f"v2_{make.lower()}_{model.lower()}_{year}_{fault_type}"


def _is_cache_valid(entry: FaultCache) -> bool:
    """Returns True if the cache entry is within its TTL."""
    return datetime.utcnow() < entry.created_at + timedelta(days=entry.ttl_days)


async def _read_fault_cache(
    session: AsyncSession, cache_key: str
) -> FaultCache | None:
    """Returns a valid (non-expired) FaultCache entry, or None on miss/expiry."""
    result = await session.execute(
        select(FaultCache).where(FaultCache.cache_key == cache_key)
    )
    entry = result.scalar_one_or_none()
    if entry is None:
        return None
    if not _is_cache_valid(entry):
        logger.info(
            "[ESTIMATOR] fault_cache EXPIRED for key=%r (created=%s ttl=%dd)",
            cache_key, entry.created_at, entry.ttl_days,
        )
        return None
    return entry


async def _write_fault_cache(
    session: AsyncSession,
    cache_key: str,
    repair_min_pence: int,
    repair_max_pence: int,
) -> None:
    """
    Upserts repair cost data into fault_cache under cache_key.
    Resets created_at on update so the TTL window slides forward.
    """
    result = await session.execute(
        select(FaultCache).where(FaultCache.cache_key == cache_key)
    )
    entry = result.scalar_one_or_none()
    if entry is not None:
        entry.repair_min_pence = repair_min_pence
        entry.repair_max_pence = repair_max_pence
        entry.created_at = datetime.utcnow()
        logger.info("[ESTIMATOR] fault_cache UPDATED for key=%r", cache_key)
    else:
        session.add(FaultCache(
            cache_key=cache_key,
            repair_min_pence=repair_min_pence,
            repair_max_pence=repair_max_pence,
            ttl_days=_FAULT_CACHE_TTL_DAYS,
        ))
        logger.info("[ESTIMATOR] fault_cache CREATED for key=%r", cache_key)
    await session.flush()


async def estimate_repairs(
    session: AsyncSession,
    listing_id: uuid.UUID,
    bus: EventBus,
) -> None:
    """
    Full repair estimation pipeline for one listing.
    1. Load listing + vehicle + detected faults
    2. For each fault → check fault_cache; on hit use cached costs directly
    3. On miss → get parts list from fault_parts, call PartsPricingService,
       write result back to fault_cache (TTL 1 day)
    4. Sum parts cost (cheapest for min, median for max) + man days
    5. Store RepairEstimate
    6. Emit REPAIR_ESTIMATED
    """
    # Load listing
    result = await session.execute(select(Listing).where(Listing.id == listing_id))
    listing = result.scalar_one_or_none()
    if listing is None:
        logger.error("estimate_repairs: listing %s not found", listing_id)
        return

    # Load vehicle
    result = await session.execute(select(Vehicle).where(Vehicle.listing_id == listing_id))
    vehicle = result.scalar_one_or_none()
    if vehicle is None:
        logger.warning("estimate_repairs: no vehicle for listing %s — skipping", listing_id)
        return

    # Load detected faults
    result = await session.execute(
        select(DetectedFault).where(DetectedFault.listing_id == listing_id)
    )
    faults = result.scalars().all()
    if not faults:
        logger.info(
            "estimate_repairs: no detected faults for listing %s — emitting zero estimate",
            listing_id,
        )

    # Resolve car_id for labour days lookup
    car_id = await _resolve_car_id(session, vehicle)

    total_parts_min = 0
    total_parts_max = 0
    total_man_days = 0.0
    unpriced_fault_types: list[str] = []

    for fault in faults:
        fault_type = fault.issue

        if fault_type not in CANONICAL_FAULT_TYPES:
            logger.warning(
                "[TAXONOMY GAP] %s — not a canonical fault type; unpriced (listing %s)",
                fault_type, listing_id,
            )
            unpriced_fault_types.append(fault_type)
            continue

        if fault_type == NON_START_UNKNOWN:
            estimate_ns = await _estimate_non_start(session, vehicle, listing, car_id)
            if estimate_ns is None:
                unpriced_fault_types.append(fault_type)
                continue
            total_parts_min += estimate_ns.parts_min_pence
            total_parts_max += estimate_ns.parts_max_pence
            total_man_days += estimate_ns.man_days
            fault.explanation = estimate_ns.explanation
            logger.info(
                "[ESTIMATOR] non_start_unknown expected cost: £%d–£%d, %.2f days",
                estimate_ns.parts_min_pence // 100, estimate_ns.parts_max_pence // 100,
                estimate_ns.man_days,
            )
            continue

        cost = await _price_fault(session, fault_type, vehicle, listing)
        if cost is None:
            unpriced_fault_types.append(fault_type)
        else:
            total_parts_min += cost[0]
            total_parts_max += cost[1]

        labour = await get_labour_days(session, fault_type, car_id)
        if labour is None:
            logger.warning("[TAXONOMY GAP] %s — no labour days seeded", fault_type)
            if fault_type not in unpriced_fault_types:
                unpriced_fault_types.append(fault_type)
        else:
            total_man_days += labour

    has_unpriced = len(unpriced_fault_types) > 0

    # Upsert RepairEstimate (unique per listing)
    result = await session.execute(
        select(RepairEstimate).where(RepairEstimate.listing_id == listing_id)
    )
    estimate = result.scalar_one_or_none()
    if estimate is None:
        estimate = RepairEstimate(
            listing_id=listing_id,
            total_parts_min_pence=total_parts_min,
            total_parts_max_pence=total_parts_max,
            total_man_days=total_man_days,
            has_unpriced_faults=has_unpriced,
            unpriced_fault_types=unpriced_fault_types,
        )
        session.add(estimate)
    else:
        estimate.total_parts_min_pence = total_parts_min
        estimate.total_parts_max_pence = total_parts_max
        estimate.total_man_days = total_man_days
        estimate.has_unpriced_faults = has_unpriced
        estimate.unpriced_fault_types = unpriced_fault_types

    await session.commit()

    logger.info(
        "Repair estimate stored for listing %s: parts £%d–£%d, %.1f man days",
        listing_id,
        total_parts_min // 100,
        total_parts_max // 100,
        total_man_days,
    )

    await bus.emit(Event(
        type=EventType.REPAIR_ESTIMATED,
        payload={
            "listing_id": str(listing_id),
            "total_parts_min_pence": estimate.total_parts_min_pence,
            "total_parts_max_pence": estimate.total_parts_max_pence,
            "total_man_days": estimate.total_man_days,
            "has_unpriced_faults": estimate.has_unpriced_faults,
        },
    ))


async def _price_fault(
    session: AsyncSession,
    fault_type: str,
    vehicle: Vehicle,
    listing: Listing,
) -> tuple[int, int] | None:
    """
    (min, max) parts cost in pence for one canonical fault on this vehicle:
    fault_cache → fault_parts priced via PartsPricingService → pre-seeded
    cars_common_problems range. None (unpriced, logged) when none of these
    gives a price — never a placeholder.
    """
    fc_key = _fault_cache_key(vehicle.make, vehicle.model, vehicle.year, fault_type)
    cache_entry = await _read_fault_cache(session, fc_key)
    if cache_entry is not None:
        logger.info(
            "[ESTIMATOR] fault_cache HIT for key=%r — min=%dp max=%dp",
            fc_key, cache_entry.repair_min_pence, cache_entry.repair_max_pence,
        )
        return cache_entry.repair_min_pence, cache_entry.repair_max_pence

    logger.info("[ESTIMATOR] fault_cache MISS for key=%r — querying parts pricing", fc_key)
    result = await session.execute(
        select(FaultPart).where(FaultPart.fault_type == fault_type)
    )
    parts = result.scalars().all()

    if not parts:
        seeded_cost = await _get_seeded_cost(session, fault_type, vehicle)
        if seeded_cost:
            logger.info(
                "[ESTIMATOR] Using seeded cost for fault '%s': £%d–£%d",
                fault_type, seeded_cost["min_pence"] // 100, seeded_cost["max_pence"] // 100,
            )
            return seeded_cost["min_pence"], seeded_cost["max_pence"]
        logger.warning("[TAXONOMY GAP] %s — no parts list and no seeded cost; unpriced", fault_type)
        return None

    # Cost ceiling = the ingestion price band, so every car we store can be priced
    if listing.price_pence > settings.max_price_pence:
        logger.info(
            "[ESTIMATOR] %s unpriced — listing above the £%d parts-search ceiling",
            fault_type, settings.max_price_pence // 100,
        )
        return None

    fault_cheapest_sum = 0
    fault_median_sum = 0
    missing_main_parts: list[str] = []
    for part in parts:
        priced = False
        try:
            pricing = await _parts_pricing_service.get_prices(
                part_name=part.part_name,
                make=vehicle.make,
                model=vehicle.model,
                year=vehicle.year,
                postcode=settings.user_postcode,
                session=session,
            )
            if pricing.results:
                cheapest = pricing.cheapest_pence or 0
                median = _parts_pricing_service.compute_median_total_pence(pricing) or cheapest
                fault_cheapest_sum += cheapest
                fault_median_sum += median
                priced = cheapest > 0 or median > 0
                logger.debug(
                    "Part '%s': cheapest=%dp, median=%dp",
                    part.part_name, cheapest, median,
                )
        except Exception:
            logger.warning(
                "Parts pricing failed for '%s' — skipping", part.part_name, exc_info=True
            )
        if not priced and not part.is_consumable:
            missing_main_parts.append(part.part_name)

    # Pricing only the oil and filters of an engine job would invent a cheap repair
    if missing_main_parts:
        logger.warning(
            "[ESTIMATOR] %s unpriced — no price for %s", fault_type, ", ".join(missing_main_parts)
        )
        return None

    if fault_cheapest_sum <= 0 and fault_median_sum <= 0:
        logger.warning("[ESTIMATOR] %s unpriced — no parts prices found", fault_type)
        return None

    try:
        await _write_fault_cache(session, fc_key, fault_cheapest_sum, fault_median_sum)
    except Exception:
        logger.warning(
            "[ESTIMATOR] Could not write fault_cache for key=%r", fc_key, exc_info=True
        )
    return fault_cheapest_sum, fault_median_sum


async def _estimate_non_start(
    session: AsyncSession,
    vehicle: Vehicle,
    listing: Listing,
    car_id: uuid.UUID | None,
) -> NonStartEstimate | None:
    """Prices each likely cause of a non-start, then takes the expected cost."""
    cause_costs: dict[str, tuple[int, int] | None] = {}
    labour_days: dict[str, float | None] = {}
    for cause in NON_START_PRIORS:
        cause_costs[cause] = await _price_fault(session, cause, vehicle, listing)
        labour_days[cause] = await get_labour_days(session, cause, car_id)
    return expected_non_start_cost(cause_costs, labour_days=labour_days)


async def get_labour_days(
    session: AsyncSession,
    fault_type: str,
    car_id: uuid.UUID | None,
) -> float | None:
    """
    Returns labour_days for this fault:
    1. Check cars_common_problems.labour_days_override for this car
    2. Fall back to common_problems.labour_days_default
    3. None if neither found — the caller treats the fault as unpriced
    """
    if car_id is not None:
        result = await session.execute(
            select(CarsCommonProblem).join(
                CommonProblem,
                CarsCommonProblem.problem_id == CommonProblem.id,
            ).where(
                CarsCommonProblem.car_id == car_id,
                CommonProblem.fault_type == fault_type,
            )
        )
        ccp = result.scalars().first()
        if ccp is not None and ccp.labour_days_override is not None:
            return ccp.labour_days_override

    # Fall back to common_problems default
    result = await session.execute(
        select(CommonProblem).where(CommonProblem.fault_type == fault_type)
    )
    problem = result.scalar_one_or_none()
    if problem is not None:
        return problem.labour_days_default

    return None


async def _resolve_car_id(
    session: AsyncSession,
    vehicle: Vehicle,
) -> uuid.UUID | None:
    """
    Finds the best matching Car record for a Vehicle instance.
    Matches by make/model/year range. Returns None if no match.
    """
    result = await session.execute(
        select(Car).where(
            Car.make == vehicle.make,
            Car.model == vehicle.model,
            Car.year_from <= vehicle.year,
            Car.year_to >= vehicle.year,
        )
    )
    car = result.scalars().first()
    return car.id if car else None


async def _get_seeded_cost(
    session: AsyncSession,
    fault_type: str,
    vehicle: Vehicle,
) -> dict | None:
    """
    Returns pre-seeded repair cost range from cars_common_problems
    for this fault+vehicle combination.
    Returns None if no seeded data exists. Rows with source system_observed
    are ignored: they were written by the retired £300–£800 placeholder.
    """
    result = await session.execute(
        select(CarsCommonProblem)
        .join(Car, CarsCommonProblem.car_id == Car.id)
        .join(CommonProblem, CarsCommonProblem.problem_id == CommonProblem.id)
        .where(
            Car.make == vehicle.make,
            Car.model == vehicle.model,
            Car.year_from <= vehicle.year,
            Car.year_to >= vehicle.year,
            CommonProblem.fault_type == fault_type,
            CarsCommonProblem.source != CommonProblemSource.SYSTEM_OBSERVED.value,
        )
    )
    ccp = result.scalars().first()
    if ccp is None:
        return None
    return {
        "min_pence": ccp.repair_parts_min_pence,
        "max_pence": ccp.repair_parts_max_pence,
    }
