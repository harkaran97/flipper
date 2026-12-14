"""
reprice_feed.py

POST /api/v1/reprice-feed — re-run estimation, valuation and scoring on listings
already in the feed, under the current rules, with NO AI calls.

Use after deploying rule changes (fault taxonomy, repair pricing, valuation,
scoring): listings scored before the change keep their old numbers until
re-priced. For each listing:

0. The write-off status is re-read from the listing text under the current rules
   and the stored exterior_condition row corrected (the scorer reads it).
1. Stored detected_faults are renamed onto the canonical taxonomy
   (fault_taxonomy.canonicalise_faults, from the evidence/explanation already
   stored): duplicates merge (highest confidence kept), non_start_unknown is
   dropped when a cause is listed. Committed before any event is emitted.
2. PROBLEMS_DETECTED is emitted; the existing workers run estimation →
   valuation → scoring inline. Each stage keeps one row per listing
   (RepairEstimate upserted, MarketValue and Opportunity replaced), so running
   this twice leaves the same single opportunity per listing.
3. The re-created opportunity keeps the old row's id, created_at, saved,
   marked_as_build and alerted — links, "Not for me", saved cars and the
   feed's 14-day window are unchanged by a re-price.
4. If scoring or valuation did not produce a fresh row, the old score is not
   one we stand behind: the opportunity is excluded (`reprice_incomplete`).

POST /api/v1/redetect-keyword does the same for listings whose faults were read
by keyword_detector while the AI was unavailable, with one difference: step 1-2
become a fresh AI detection (problem_detector, replacing the keyword faults).
A listing whose AI call fails again is left exactly as it was.

Valuation re-uses valuation_index rows fresher than 30 days (no API calls);
parts prices come from the 24h cache where present. Shares the 5-minute
cooldown with /trigger-poll and /rescore-all.
"""
import logging
import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, BackgroundTasks, Depends, Query
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from sqlalchemy import delete, exists, or_, select, update

from app.api.deps import get_bus
from app.api.trigger_poll import _COOLDOWN_SECONDS, _seconds_since_last_trigger
import app.api.trigger_poll as trigger_poll_module
from app.events.bus import EventBus
from app.events.types import Event, EventType
from app.models.enums import OpportunityClass
from app.models.exterior_condition import ExteriorCondition
from app.models.fault import DetectedFault
from app.models.listing import Listing
from app.models.market_value import MarketValue
from app.models.opportunity import Opportunity
from app.services.fault_taxonomy import canonicalise_faults
from app.services.problem_detector import DETECTED_AI, detect_problems, detect_writeoff_from_text

logger = logging.getLogger(__name__)

router = APIRouter()

_EXCLUDED_PREFIX = "excluded:"
_INCOMPLETE_REASON = "reprice_incomplete"


def plan_fault_renames(faults: list[dict]) -> tuple[dict[str, str], list[str]]:
    """
    Works out how to bring stored faults onto the canonical taxonomy.

    faults: one dict per detected_faults row — id, issue, evidence, explanation,
    confidence. Merging follows canonicalise_faults exactly (one row per
    canonical type, highest confidence kept, first by id on a tie;
    non_start_unknown dropped when a cause is listed).

    Returns (renames, delete_ids): renames maps a surviving row's id to its new
    issue (only rows whose name changes); delete_ids are the merged-away rows.
    Already-canonical input returns ({}, []).
    """
    ordered = sorted(faults, key=lambda f: str(f["id"]))
    survivors = canonicalise_faults([
        {
            "id": str(f["id"]),
            "fault_type": f.get("issue") or "",
            "evidence": f.get("evidence") or "",
            "explanation": f.get("explanation") or "",
            "confidence": f.get("confidence") or 0,
        }
        for f in ordered
    ])
    kept = {s["id"]: s["fault_type"] for s in survivors}
    renames = {
        str(f["id"]): kept[str(f["id"])]
        for f in ordered
        if str(f["id"]) in kept and kept[str(f["id"])] != f.get("issue")
    }
    delete_ids = [str(f["id"]) for f in ordered if str(f["id"]) not in kept]
    return renames, delete_ids


async def _canonicalise_stored_faults(session, listing: Listing) -> int:
    """Renames/merges this listing's detected_faults in place. Returns rows changed."""
    rows = (await session.execute(
        select(DetectedFault).where(DetectedFault.listing_id == listing.id)
    )).scalars().all()
    renames, delete_ids = plan_fault_renames([
        {"id": r.id, "issue": r.issue, "evidence": r.evidence,
         "explanation": r.explanation, "confidence": r.confidence}
        for r in rows
    ])
    for row in rows:
        if str(row.id) in renames:
            logger.info("[REPRICE] listing=%s fault %r → %r", listing.id, row.issue, renames[str(row.id)])
            row.issue = renames[str(row.id)]
    if delete_ids:
        logger.info("[REPRICE] listing=%s merged away %d duplicate fault row(s)", listing.id, len(delete_ids))
        await session.execute(
            delete(DetectedFault).where(DetectedFault.id.in_([uuid.UUID(i) for i in delete_ids]))
        )
    return len(renames) + len(delete_ids)


async def reprice_listing(
    bus: EventBus, listing_id: uuid.UUID, redetect: bool = False,
) -> tuple[str | None, str | None, str]:
    """
    Re-prices one listing (see module docstring). Returns
    (old_class, new_class, reason). Raises on unexpected errors — the caller logs.
    redetect: run AI fault detection again (replacing stored faults) instead of
    renaming the stored ones; if the AI is unavailable nothing changes.
    """
    from app.core.database import AsyncSessionLocal

    async with AsyncSessionLocal() as session:
        listing = (await session.execute(select(Listing).where(Listing.id == listing_id))).scalar_one_or_none()
        if listing is None:
            return None, None, "listing_not_found"
        old_opp = (await session.execute(
            select(Opportunity).where(Opportunity.listing_id == listing_id)
        )).scalar_one_or_none()
        old = None
        if old_opp is not None:
            old = {
                "id": old_opp.id, "class": old_opp.opportunity_class,
                "created_at": _utc_naive(old_opp.created_at),
                "saved": old_opp.saved, "marked_as_build": old_opp.marked_as_build, "alerted": old_opp.alerted,
            }
        old_mv_id = (await session.execute(
            select(MarketValue.id).where(MarketValue.listing_id == listing_id)
        )).scalar_one_or_none()
        exterior = (await session.execute(
            select(ExteriorCondition).where(ExteriorCondition.listing_id == listing_id)
        )).scalars().first()
        write_off = exterior.write_off_category if exterior is not None else None

        if not redetect:
            changed = await _canonicalise_stored_faults(session, listing)
            # Write-off status is re-read from the text under the current rules: the stored one
            # may come from the old substring check ("not cat N" → cat_n, "misfire" → fire)
            fresh = detect_writeoff_from_text(listing.title, listing.description or "").value
            if exterior is not None and fresh != write_off:
                logger.info("[REPRICE] listing=%s write-off %s → %s", listing_id, write_off, fresh)
                exterior.write_off_category = fresh
            write_off = fresh
            # The scorer records a fresh reason; a stale one would miscount coverage
            if listing.skip_reason and listing.skip_reason.startswith(_EXCLUDED_PREFIX):
                listing.skip_reason = None
            fault_ids = (await session.execute(
                select(DetectedFault.id).where(DetectedFault.listing_id == listing_id)
            )).scalars().all()
            await session.commit()

    if redetect:
        changed = 0
        # detect_problems commits, then emits PROBLEMS_DETECTED: estimation → valuation → scoring inline
        async with AsyncSessionLocal() as session:
            outcome = await detect_problems(
                session, listing_id, bus, allow_keyword_fallback=False, replace_existing=True,
            )
        if outcome != DETECTED_AI:
            return (old or {}).get("class"), (old or {}).get("class"), f"not_redetected:{outcome}"
    else:
        # Commit first (above), then emit: estimation → valuation → scoring run inline
        await bus.emit(Event(
            type=EventType.PROBLEMS_DETECTED,
            payload={
                "listing_id": str(listing_id),
                "fault_count": len(fault_ids),
                "fault_ids": [str(i) for i in fault_ids],
                "write_off_category": write_off or "clean",
                "reprice": True,
            },
        ))

    async with AsyncSessionLocal() as session:
        listing = (await session.execute(select(Listing).where(Listing.id == listing_id))).scalar_one()
        new_opp = (await session.execute(
            select(Opportunity).where(Opportunity.listing_id == listing_id)
        )).scalar_one_or_none()
        new_mv_id = (await session.execute(
            select(MarketValue.id).where(MarketValue.listing_id == listing_id)
        )).scalar_one_or_none()

        if new_opp is None:
            return (old or {}).get("class"), None, "not_scored"

        rescored = old is None or new_opp.id != old["id"]
        valued = new_mv_id is not None and new_mv_id != old_mv_id
        if not (rescored and valued):
            # Old numbers survive (or rest on an old valuation) — not a profit we stand behind
            new_opp.opportunity_class = OpportunityClass.EXCLUDE.value
            listing.skip_reason = f"{_EXCLUDED_PREFIX}{_INCOMPLETE_REASON}"
            reason = _INCOMPLETE_REASON + ("" if rescored else ":not_rescored") + ("" if valued else ":no_valuation")
        elif new_opp.opportunity_class == OpportunityClass.EXCLUDE.value:
            skip = listing.skip_reason or ""
            reason = skip[len(_EXCLUDED_PREFIX):] if skip.startswith(_EXCLUDED_PREFIX) else (skip or "excluded")
        else:
            reason = f"profit=£{new_opp.true_profit_pence // 100} faults_renamed={changed}"
        new_class = new_opp.opportunity_class

        if old is not None and new_opp.id != old["id"]:
            # Same identity as before the re-price: links, hidden cards, saved cars, 14-day window
            await session.execute(
                update(Opportunity)
                .where(Opportunity.listing_id == listing_id)
                .values(
                    id=old["id"], created_at=old["created_at"], saved=old["saved"],
                    marked_as_build=old["marked_as_build"], alerted=old["alerted"],
                    opportunity_class=new_class,
                )
            )
        await session.commit()

    return (old or {}).get("class"), new_class, reason


_MAX_AI_MISSES_IN_A_ROW = 3  # re-detection: the AI is down, not one listing's problem


async def reprice_listings(bus: EventBus, listing_ids: list[uuid.UUID], redetect: bool = False) -> dict:
    """Re-prices each listing in turn; one failure never stops the rest."""
    summary = {"total": len(listing_ids), "repriced": 0, "failed": 0, "changed_class": 0, "now_excluded": 0,
               "not_redetected": 0}
    ai_misses_in_a_row = 0
    for listing_id in listing_ids:
        try:
            old_class, new_class, reason = await reprice_listing(bus, listing_id, redetect=redetect)
            logger.info("[REPRICE] listing=%s old_class=%s new_class=%s reason=%s",
                        listing_id, old_class, new_class, reason)
            if reason.startswith("not_redetected"):
                summary["not_redetected"] += 1
                ai_misses_in_a_row += 1
                if ai_misses_in_a_row >= _MAX_AI_MISSES_IN_A_ROW:
                    logger.error("[REPRICE] AI unavailable for %d listings in a row — stopping re-detection",
                                 ai_misses_in_a_row)
                    break
                continue
            ai_misses_in_a_row = 0
            summary["repriced"] += 1
            if old_class != new_class:
                summary["changed_class"] += 1
            if new_class in (None, OpportunityClass.EXCLUDE.value) and old_class != new_class:
                summary["now_excluded"] += 1
        except Exception as e:
            summary["failed"] += 1
            logger.error("[REPRICE] listing=%s failed: %s", listing_id, e, exc_info=True)
    logger.info("[REPRICE] done total=%d repriced=%d failed=%d changed_class=%d now_excluded=%d not_redetected=%d",
                summary["total"], summary["repriced"], summary["failed"],
                summary["changed_class"], summary["now_excluded"], summary["not_redetected"])
    return summary


async def select_listing_ids(session, all_listings: bool = False) -> list[uuid.UUID]:
    """Listings with a non-exclude opportunity (the feed), or every listing that went through
    fault detection (it has faults or an exterior condition row — a fault-free car wrongly
    excluded as a write-off has only the latter)."""
    if all_listings:
        stmt = select(Listing.id).where(
            Listing.processed == True,  # noqa: E712
            or_(
                exists().where(DetectedFault.listing_id == Listing.id),
                exists().where(ExteriorCondition.listing_id == Listing.id),
            ),
        )
    else:
        stmt = select(Opportunity.listing_id).where(
            Opportunity.opportunity_class != OpportunityClass.EXCLUDE.value
        )
    return list((await session.execute(stmt)).scalars().all())


def _utc_naive(dt: datetime | None) -> datetime | None:
    """
    Production's opportunities.created_at is TIMESTAMPTZ (reads back aware) while the model
    writes TIMESTAMP: writing the aware value back failed, and with it the restore of
    saved / marked_as_build / alerted on every re-priced card.
    """
    if dt is not None and dt.tzinfo is not None:
        return dt.astimezone(timezone.utc).replace(tzinfo=None)
    return dt


_running = False  # one reprice at a time: overlapping runs could restore the wrong saved flag


async def _run_reprice(bus: EventBus, listing_ids: list[uuid.UUID], redetect: bool = False) -> None:
    global _running
    try:
        await reprice_listings(bus, listing_ids, redetect=redetect)
    except Exception as e:
        logger.error("[REPRICE] run failed: %s", e, exc_info=True)
    finally:
        _running = False


@router.post("/reprice-feed", status_code=202)
async def reprice_feed(
    background_tasks: BackgroundTasks,
    all: bool = Query(default=False, description="Every listing that went through fault detection"),
    bus: EventBus = Depends(get_bus),
) -> dict:
    """
    Re-run estimation, valuation and scoring (no AI) on the live feed.
    Returns {"listings_queued": N}, or 429 within the shared cooldown window.
    """
    global _running
    if _running:
        return JSONResponse(
            status_code=429,
            content={"status": "running", "message": "A reprice is already running"},
        )
    elapsed = _seconds_since_last_trigger()
    if elapsed is not None and elapsed < _COOLDOWN_SECONDS:
        return JSONResponse(
            status_code=429,
            content={
                "status": "cooldown",
                "message": "Poll triggered recently, please wait before refreshing again",
                "retry_after_seconds": int(_COOLDOWN_SECONDS - elapsed),
            },
        )

    from app.core.database import AsyncSessionLocal
    async with AsyncSessionLocal() as session:
        listing_ids = await select_listing_ids(session, all)

    trigger_poll_module._last_triggered_at = datetime.now(timezone.utc)
    logger.info("[REPRICE] Queuing %d listings (all=%s)", len(listing_ids), all)
    _running = True
    background_tasks.add_task(_run_reprice, bus, listing_ids)
    return {"listings_queued": len(listing_ids)}


@router.post("/redetect-keyword", status_code=202)
async def redetect_keyword(
    background_tasks: BackgroundTasks,
    bus: EventBus = Depends(get_bus),
) -> dict:
    """
    Redo, with the AI, every listing whose faults were read by keyword_detector
    (listings.fault_detection = 'keyword'), then re-estimate, re-value and re-score it.
    Card id, created_at, saved, marked_as_build and alerted are kept. One AI call per
    listing; stops after 3 AI failures in a row. Returns {"listings_queued": N}.
    """
    global _running
    if _running:
        return JSONResponse(
            status_code=429,
            content={"status": "running", "message": "A reprice is already running"},
        )
    from app.core.database import AsyncSessionLocal
    async with AsyncSessionLocal() as session:
        listing_ids = list((await session.execute(
            select(Listing.id).where(Listing.fault_detection == "keyword")
        )).scalars().all())

    logger.info("[REPRICE] Queuing %d keyword-detected listings for AI re-detection", len(listing_ids))
    _running = True
    background_tasks.add_task(_run_reprice, bus, listing_ids, True)
    return {"listings_queued": len(listing_ids)}


class RestoredFlags(BaseModel):
    """One opportunity's identity and user flags, as they were before a failed restore."""
    listing_id: uuid.UUID
    old_opportunity_id: uuid.UUID
    saved: bool
    marked_as_build: bool
    alerted: bool
    created_at: datetime


@router.post("/restore-opportunity-flags")
async def restore_opportunity_flags(rows: list[RestoredFlags]) -> dict:
    """
    Put back id, created_at, saved, marked_as_build and alerted on re-priced cards whose
    restore failed (Dec 2026: aware created_at written to a TIMESTAMP column). The values
    come from the failed UPDATE's logged parameters. A listing with no current card is
    skipped; each row is its own transaction.
    """
    from app.core.database import AsyncSessionLocal
    restored, skipped = 0, 0
    for r in rows:
        try:
            async with AsyncSessionLocal() as session:
                result = await session.execute(
                    update(Opportunity)
                    .where(Opportunity.listing_id == r.listing_id)
                    .values(id=r.old_opportunity_id, created_at=_utc_naive(r.created_at), saved=r.saved,
                            marked_as_build=r.marked_as_build, alerted=r.alerted)
                )
                await session.commit()
            if result.rowcount:
                restored += 1
            else:
                skipped += 1
        except Exception:
            logger.error("[RESTORE] listing=%s failed", r.listing_id, exc_info=True)
            skipped += 1
    logger.info("[RESTORE] opportunity flags restored=%d skipped=%d", restored, skipped)
    return {"restored": restored, "skipped": skipped}
