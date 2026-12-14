"""
problem_detector.py

Orchestrates problem detection for a listing.
Checks cars_common_problems for known faults, calls ai_service (one Haiku call),
then maps every AI fault onto the canonical taxonomy (services/fault_taxonomy.py).
When the AI is unavailable (no credit, outage, refusal) the listing is read by
keyword_detector instead: faults stored with source="keyword" and
listings.fault_detection="keyword", so POST /redetect-keyword can redo them.
A fault outside the taxonomy is stored as "other:<name>" and logged — it is
never given an invented cost (TASK_042 W2).
"""
import logging
import uuid
from datetime import datetime, timezone

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.events.bus import EventBus
from app.events.types import Event, EventType
from app.models.car import Car
from app.models.cars_common_problems import CarsCommonProblem
from app.models.common_problem import CommonProblem
from app.models.enums import FaultSource, WriteOffCategory
from app.models.exterior_condition import ExteriorCondition
from app.models.fault import DetectedFault
from app.models.listing import Listing
from app.models.listing_fault_outcome import ListingFaultOutcome
from app.models.vehicle import Vehicle
from app.services.ai_service import AIUnavailableError, detect_problems_ai
from app.services.fault_taxonomy import OTHER_PREFIX, canonicalise_faults
from app.services.keyword_detector import detect_problems_keywords

logger = logging.getLogger(__name__)

WRITEOFF_KEYWORDS = {
    WriteOffCategory.CAT_A: ["cat a", "category a", "cat-a"],
    WriteOffCategory.CAT_B: ["cat b", "category b", "cat-b"],
    WriteOffCategory.CAT_S: ["cat s", "cat c", "category s", "category c",
                              "structural damage", "chassis damage"],
    WriteOffCategory.CAT_N: ["cat n", "cat d", "category n", "category d",
                              "non-structural", "insurance write-off",
                              "write off", "written off", "salvage"],
    WriteOffCategory.FLOOD: ["flood damage", "flood damaged", "water ingress",
                              "submerged", "tidemark", "flood"],
    WriteOffCategory.FIRE: ["fire damage", "fire damaged", "burnt out",
                             "fire", "burned"],
}


def detect_writeoff_from_text(title: str, description: str) -> WriteOffCategory:
    """
    Fast keyword-based write-off detection before AI runs.
    Returns WriteOffCategory.CLEAN if no write-off keywords found.
    Cat A and Cat B set opportunity_class to EXCLUDE immediately.

    Priority order: CAT_A > CAT_B > CAT_S > FLOOD > FIRE > CAT_N
    More specific categories checked first to avoid false matches.
    """
    text = f"{title} {description}".lower()

    # Check in priority order — most severe / specific first
    for category in [
        WriteOffCategory.CAT_A,
        WriteOffCategory.CAT_B,
        WriteOffCategory.CAT_S,
        WriteOffCategory.FLOOD,
        WriteOffCategory.FIRE,
        WriteOffCategory.CAT_N,
    ]:
        for keyword in WRITEOFF_KEYWORDS[category]:
            if keyword in text:
                return category

    return WriteOffCategory.CLEAN


async def get_known_problems_for_car(
    session: AsyncSession,
    make: str,
    model: str,
    year: int,
) -> list[CarsCommonProblem]:
    """
    Returns known problems for this car from cars_common_problems.
    Matches on make + model + year within year_from/year_to range.
    Returns empty list if car not yet in our reference data.
    """
    result = await session.execute(
        select(CarsCommonProblem)
        .join(Car, CarsCommonProblem.car_id == Car.id)
        .where(
            Car.make == make,
            Car.model == model,
            Car.year_from <= year,
            Car.year_to >= year,
        )
    )
    return list(result.scalars().all())


# detect_problems outcomes
DETECTED_AI = "ai"
DETECTED_KEYWORD = "keyword"
AI_UNAVAILABLE = "ai_unavailable"
SKIPPED = "skipped"


async def detect_problems(
    session: AsyncSession,
    listing_id: uuid.UUID,
    bus: EventBus,
    *,
    allow_keyword_fallback: bool = True,
    replace_existing: bool = False,
) -> str:
    """
    Full problem detection pipeline for one listing.
    1. Load listing + vehicle data
    2. Check write-off keywords first (fast, no AI)
    3. Check cars_common_problems for known faults (no AI needed for known combos)
    4. Run AI detection for novel fault identification and condition assessment
    5. Map AI fault names onto the canonical taxonomy; log "other:" gaps
    6. Store results in detected_faults + exterior_condition
    7. Emit PROBLEMS_DETECTED

    NOTE: No opportunity classification here. That happens in TASK_006
    once repair costs (TASK_004) and market value (TASK_005) are available.

    allow_keyword_fallback: when the AI is unavailable, read the listing with
      keyword_detector (default). False: leave everything as it was and return
      AI_UNAVAILABLE (re-detection must not swap keyword results for keyword results).
    replace_existing: delete this listing's stored faults, exterior condition and
      fault outcomes before storing the new ones (re-detection of a processed listing).

    Returns DETECTED_AI, DETECTED_KEYWORD, AI_UNAVAILABLE or SKIPPED.
    """
    logger.info("[DETECTOR] Step 1: Loading listing %s from DB", listing_id)

    # 1. Load listing + vehicle data
    result = await session.execute(
        select(Listing).where(Listing.id == listing_id)
    )
    listing = result.scalar_one_or_none()
    if listing is None:
        logger.error("[DETECTOR] Step 1 FAILED: Listing %s not found in DB", listing_id)
        return SKIPPED

    logger.info(
        "[DETECTOR] Step 1 OK: Listing fetched — title=%r, description_len=%d, processed=%s",
        listing.title,
        len(listing.description or ""),
        listing.processed,
    )

    result = await session.execute(
        select(Vehicle).where(Vehicle.listing_id == listing_id)
    )
    vehicle = result.scalar_one_or_none()

    # Use vehicle data if available, otherwise defaults
    make = vehicle.make if vehicle else "Unknown"
    model = vehicle.model if vehicle else "Unknown"
    year = vehicle.year if vehicle else 0
    fuel_type = vehicle.fuel_type if vehicle else None
    transmission = vehicle.transmission if vehicle else None
    mileage = vehicle.mileage if vehicle else None
    body_type = vehicle.body_type if vehicle else None
    engine_code = None  # Not yet in vehicle model, will be added in enrichment

    if vehicle:
        logger.info(
            "[DETECTOR] Step 1 OK: Vehicle fetched — %s %s %d fuel=%s transmission=%s mileage=%s",
            make, model, year, fuel_type, transmission, mileage,
        )
    else:
        logger.warning(
            "[DETECTOR] Step 1 WARN: No vehicle row found for listing %s — using Unknown defaults",
            listing_id,
        )

    # Determine which fields need AI inference (those not populated from eBay specifics)
    missing_fields: list[str] = []
    if vehicle:
        for field_name, value in [
            ("make", make if make != "Unknown" else None),
            ("model", model if model != "Unknown" else None),
            ("year", year or None),
            ("fuel_type", fuel_type),
            ("engine_cc", vehicle.engine_cc),
            ("transmission", transmission),
            ("mileage", mileage),
            ("body_type", body_type),
        ]:
            if not value:
                missing_fields.append(field_name)
    else:
        missing_fields = ["make", "model", "year", "fuel_type", "engine_cc",
                          "transmission", "mileage", "body_type"]

    # 2. Check write-off keywords first (fast, no AI)
    logger.info("[DETECTOR] Step 2: Running write-off keyword check")
    write_off_category = detect_writeoff_from_text(
        listing.title, listing.description or ""
    )
    logger.info(
        "[DETECTOR] Step 2 OK: Write-off result = %s", write_off_category.value
    )

    # 3. Check cars_common_problems for known faults
    logger.info(
        "[DETECTOR] Step 3: Querying known problems for %s %s %d",
        make, model, year,
    )
    known_problems = await get_known_problems_for_car(session, make, model, year)
    logger.info("[DETECTOR] Step 3 OK: Found %d known problem(s)", len(known_problems))

    known_fault_types = set()
    if known_problems:
        # Load fault_type names for known problems
        problem_ids = [kp.problem_id for kp in known_problems]
        result = await session.execute(
            select(CommonProblem).where(CommonProblem.id.in_(problem_ids))
        )
        problems_by_id = {p.id: p for p in result.scalars().all()}
        known_fault_types = {
            problems_by_id[kp.problem_id].fault_type
            for kp in known_problems
            if kp.problem_id in problems_by_id
        }
        logger.info("[DETECTOR] Step 3 OK: Known fault types = %s", known_fault_types)

    # 4. Run AI detection
    logger.info(
        "[DETECTOR] Step 4: Calling AI — make=%s model=%s year=%d known_faults=%d",
        make, model, year, len(known_problems),
    )
    try:
        ai_result = await detect_problems_ai(
            make=make,
            model=model,
            year=year,
            fuel_type=fuel_type,
            engine_code=engine_code,
            title=listing.title,
            description=listing.description or "",
            known_fault_count=len(known_problems),
            has_unknown_faults=False,  # Will be determined after first pass
            transmission=transmission,
            mileage=mileage,
            body_type=body_type,
            price_pence=listing.price_pence,
            missing_fields=missing_fields,
        )
    except AIUnavailableError as e:
        if not allow_keyword_fallback:
            logger.error("[DETECTOR] Step 4 FAILED: AI unavailable for listing %s (%s) — left as it was",
                         listing_id, e)
            await session.rollback()
            return AI_UNAVAILABLE
        # Never the stub: its made-up fault was stored as real on every listing once.
        # Keyword results are marked so they can be redone with the AI later.
        logger.warning("[DETECTOR] Step 4: AI unavailable for listing %s (%s) — using keyword detection",
                       listing_id, e)
        ai_result = detect_problems_keywords(
            listing.title, listing.description or "", missing_fields=missing_fields,
            transmission=transmission,
        )
    method = ai_result.get("detection_method") or DETECTED_AI
    logger.info(
        "[DETECTOR] Step 4 OK: AI returned %d mechanical_fault(s), write_off=%s, "
        "driveable=%s, overall_confidence=%s",
        len(ai_result.get("mechanical_faults", [])),
        ai_result.get("write_off_category"),
        ai_result.get("driveable"),
        ai_result.get("overall_confidence"),
    )

    # 4b. Not a whole car → stop before any further spend (LinkUp enrichment,
    # repair estimation, valuation). Commit before returning; nothing is emitted.
    if ai_result.get("listing_type") == "parts_only":
        logger.info(
            "[DETECTOR] Step 4b: Listing %s classified parts_only by AI — skipping: %r",
            listing_id, listing.title[:60],
        )
        listing.skip_reason = "not_whole_vehicle_ai"
        listing.fault_detection = method
        listing.processed = True
        await session.commit()
        return method

    # 4c. Persist vehicle fields the AI inferred (only fields that are missing)
    if vehicle is not None:
        _apply_inferred_vehicle_fields(vehicle, ai_result.get("vehicle") or {})
        make, model, year = vehicle.make, vehicle.model, vehicle.year

    # 4d. Year still unknown → cannot value the car; stop before valuation spend
    if not year:
        logger.info(
            "[DETECTOR] Step 4d: Listing %s has no known year after AI inference — skipping",
            listing_id,
        )
        listing.skip_reason = "year_unknown"
        listing.fault_detection = method
        listing.processed = True
        await session.commit()
        return method

    if replace_existing:
        for model_cls in (DetectedFault, ExteriorCondition, ListingFaultOutcome):
            await session.execute(delete(model_cls).where(model_cls.listing_id == listing_id))
        if listing.skip_reason and listing.skip_reason.startswith("excluded:"):
            listing.skip_reason = None  # the scorer records a fresh reason; a stale one miscounts coverage
        logger.info("[DETECTOR] Step 5: Replaced earlier faults/condition for listing %s", listing_id)

    # 5. Process AI results — store detected faults
    logger.info("[DETECTOR] Step 5: Saving detected faults to DB (method=%s)", method)
    detected_fault_ids = []
    canonical_faults = canonicalise_faults(ai_result.get("mechanical_faults", []))
    for i, fault in enumerate(canonical_faults):
        fault_type = fault["fault_type"]
        severity = fault.get("severity", "medium")
        confidence = fault.get("confidence", 0.5)

        # Determine source
        if method == DETECTED_KEYWORD:
            source = FaultSource.KEYWORD.value
        elif fault_type in known_fault_types:
            source = FaultSource.PRE_SEEDED.value
        else:
            source = FaultSource.AI.value

        logger.info(
            "[DETECTOR] Step 5: Saving fault %d/%d — type=%r severity=%s confidence=%.2f source=%s",
            i + 1,
            len(canonical_faults),
            fault_type,
            severity,
            confidence,
            source,
        )

        detected = DetectedFault(
            listing_id=listing_id,
            issue=fault_type,
            confidence=confidence,
            severity=severity,
            source=source,
            evidence=(fault.get("evidence") or None),
            explanation=(fault.get("explanation") or None),
        )
        session.add(detected)
        await session.flush()
        detected_fault_ids.append(str(detected.id))
        logger.info("[DETECTOR] Step 5 OK: Fault saved with id=%s", detected.id)

        if fault_type.startswith(OTHER_PREFIX):
            logger.warning(
                "[TAXONOMY GAP] %s — listing %s (%s %s %d), evidence=%r",
                fault_type, listing_id, make, model, year, fault.get("evidence"),
            )

    logger.info(
        "[DETECTOR] Step 5 OK: %d fault(s) saved — ids=%s",
        len(detected_fault_ids),
        detected_fault_ids,
    )

    # 5c. Store recent_work on listing
    recent_work = ai_result.get("recent_work", [])
    if recent_work or replace_existing:
        listing.recent_work_json = recent_work or None
        logger.info("[DETECTOR] Step 5c: Stored %d recent_work item(s) on listing", len(recent_work))
    # 5c. Record outcomes for Bayesian training dataset
    ai_overall_confidence = ai_result.get("overall_confidence")
    for fault in canonical_faults:
        fault_type = fault["fault_type"]
        try:
            outcome = ListingFaultOutcome(
                listing_id=listing_id,
                make=vehicle.make if vehicle else None,
                model=vehicle.model if vehicle else None,
                year=vehicle.year if vehicle else None,
                mileage=vehicle.mileage if vehicle else None,
                fuel_type=vehicle.fuel_type if vehicle else None,
                predicted_fault_type=fault_type,
                predicted_confidence=fault.get("confidence"),
                predicted_severity=fault.get("severity"),
                ai_overall_confidence=ai_overall_confidence,
            )
            session.add(outcome)
            logger.info(
                "[DETECTOR] Step 5c: Outcome recorded for fault '%s' — listing=%s",
                fault_type,
                listing_id,
            )
        except Exception as exc:
            logger.warning(
                "[DETECTOR] Step 5c WARN: Failed to record outcome for fault '%s' — %s",
                fault_type,
                exc,
            )

    # 5d. Update Vehicle trim if AI returned one and it is not already set
    ai_trim = ai_result.get("trim")
    if vehicle is not None and ai_trim and not vehicle.trim:
        vehicle.trim = ai_trim
        logger.info("[DETECTOR] Step 5d: Vehicle trim set to %r from AI", ai_trim)

    # 6. Store exterior condition
    logger.info("[DETECTOR] Step 6: Saving exterior condition")
    exterior = ai_result.get("exterior", {})
    ext_condition = ExteriorCondition(
        listing_id=listing_id,
        write_off_category=write_off_category.value,
        panel_damage_severity=_normalise_severity(exterior.get("panel_damage_severity")),
        panel_damage_notes=exterior.get("panel_damage_notes") or None,
        rust_severity=_normalise_severity(exterior.get("rust_severity")),
        rust_notes=exterior.get("rust_notes") or None,
        paint_severity=_normalise_severity(exterior.get("paint_severity")),
        glass_severity=_normalise_severity(exterior.get("glass_severity")),
        interior_severity=_normalise_severity(exterior.get("interior_severity")),
        flood_damage=exterior.get("flood_damage", False),
        fire_damage=exterior.get("fire_damage", False),
        overall_severity=_normalise_severity(exterior.get("overall_severity")),
    )
    session.add(ext_condition)

    # Mark listing as processed
    listing.processed = True
    listing.fault_detection = method
    logger.info("[DETECTOR] Step 6 OK: ExteriorCondition added, marking listing.processed=True")
    await session.commit()
    logger.info("[DETECTOR] Step 6 OK: DB commit complete")

    # 7. Emit PROBLEMS_DETECTED
    logger.info("[DETECTOR] Step 7: Emitting PROBLEMS_DETECTED event")
    await bus.emit(Event(
        type=EventType.PROBLEMS_DETECTED,
        payload={
            "listing_id": str(listing_id),
            "fault_count": len(detected_fault_ids),
            "fault_ids": detected_fault_ids,
            "write_off_category": write_off_category.value,
            "driveable": ai_result.get("driveable"),
            "overall_confidence": ai_result.get("overall_confidence", 0.0),
        },
    ))

    logger.info(
        "[DETECTOR] Step 7 OK: PROBLEMS_DETECTED emitted — listing=%s faults=%d write_off=%s",
        listing_id, len(detected_fault_ids), write_off_category.value,
    )
    return method


_VEHICLE_STR_LIMITS = {"make": 100, "model": 100, "fuel_type": 50, "transmission": 50, "body_type": 100}


def _is_missing(value) -> bool:
    return value is None or value == "" or value == "Unknown" or value == 0


def _apply_inferred_vehicle_fields(vehicle: Vehicle, inferred: dict) -> None:
    """
    Write AI-inferred fields onto the Vehicle row, only where the current value
    is missing (None, "Unknown" or 0). Values from eBay item specifics are facts
    and are never overwritten. Out-of-range values are ignored.
    """
    max_year = datetime.now(timezone.utc).year + 1

    year = inferred.get("year")
    if _is_missing(vehicle.year) and isinstance(year, int) and 1980 <= year <= max_year:
        vehicle.year = year
        logger.info("[DETECTOR] Step 4c: Vehicle year set to %d from AI", year)

    mileage = inferred.get("mileage")
    if _is_missing(vehicle.mileage) and isinstance(mileage, int) and 0 < mileage <= 500000:
        vehicle.mileage = mileage
        logger.info("[DETECTOR] Step 4c: Vehicle mileage set to %d from AI", mileage)

    for field, limit in _VEHICLE_STR_LIMITS.items():
        value = inferred.get(field)
        if isinstance(value, str) and value.strip() and _is_missing(getattr(vehicle, field)):
            setattr(vehicle, field, value.strip()[:limit])
            logger.info("[DETECTOR] Step 4c: Vehicle %s set to %r from AI", field, value.strip()[:limit])


def _normalise_severity(value: str | None) -> str | None:
    """Normalise severity value from AI, returning None for 'none' or empty."""
    if not value or value == "none":
        return None
    return value
