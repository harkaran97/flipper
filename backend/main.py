"""
main.py

Flipper's FastAPI app: API routers, the mobile web app, startup (tables, reference
data, event workers) and the background loops — the daily eBay ingestion poll
(workers/ingestion_worker.py) and the daily sold-price tracker (services/sold_tracker.py).
"""
import asyncio
import logging
from datetime import datetime, timedelta, timezone
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles

from app.api.device_tokens import router as device_tokens_router
from app.api.ebay_compliance import router as ebay_compliance_router
from app.api.health import router as health_router
from app.api.opportunities import router as opportunities_router
from app.api.refresh import router as refresh_router
from app.api.reset_pipeline import router as reset_pipeline_router
from app.api.rescore_all import router as rescore_all_router
from app.api.reprice_feed import router as reprice_feed_router
from app.api.status import router as status_router
from app.api.trigger_poll import router as trigger_poll_router
from app.core.logging import setup_logging
from app.events.bus import EventBus
from config import settings

app = FastAPI(title="Flipper API", version="0.1.0")
app.include_router(health_router)
app.include_router(opportunities_router, prefix="/api/v1")
app.include_router(refresh_router, prefix="/api/v1")
app.include_router(device_tokens_router, prefix="/api/v1")
app.include_router(reset_pipeline_router, prefix="/api/v1")
app.include_router(trigger_poll_router, prefix="/api/v1")
app.include_router(rescore_all_router, prefix="/api/v1")
app.include_router(reprice_feed_router, prefix="/api/v1")
app.include_router(ebay_compliance_router, prefix="/api/v1")
app.include_router(status_router, prefix="/api/v1")

# Mobile web app (replaces the iOS app): static files, same origin as the API
app.mount("/app", StaticFiles(directory=Path(__file__).parent / "app" / "web", html=True), name="web")


@app.get("/", include_in_schema=False)
async def root():
    return RedirectResponse("/app/")

logger = logging.getLogger(__name__)

bus = EventBus()

SOLD_TRACKER_HOUR_UTC = 6   # before the 09:00 ingestion poll, so the day's valuations see it


def next_sold_tracker_run(now: datetime | None = None) -> datetime:
    """The next SOLD_TRACKER_HOUR_UTC:00 UTC (tomorrow when already past today's)."""
    now = now or datetime.now(timezone.utc)
    candidate = now.replace(hour=SOLD_TRACKER_HOUR_UTC, minute=0, second=0, microsecond=0)
    if now >= candidate:
        candidate += timedelta(days=1)
    return candidate


async def sold_tracker_loop() -> None:
    """
    Runs services/sold_tracker.run_sold_tracker once a day with its own session.
    Catches every exception inside the loop (scheduling included) so the task can never
    die silently; after a failure it waits an hour before rescheduling.
    """
    from app.core.database import AsyncSessionLocal
    from app.services.sold_tracker import run_sold_tracker

    while True:
        try:
            next_run = next_sold_tracker_run()
            wait_seconds = max(0.0, (next_run - datetime.now(timezone.utc)).total_seconds())
            logger.info("[SOLD TRACKER] next run %s", next_run.strftime("%Y-%m-%dT%H:%M:%SZ"))
            await asyncio.sleep(wait_seconds)
            async with AsyncSessionLocal() as session:
                stats = await run_sold_tracker(session)
            logger.info("[SOLD TRACKER] daily run complete: %s", stats)
        except Exception as e:
            logger.error("[SOLD TRACKER] loop failed: %s", e, exc_info=True)
            await asyncio.sleep(3600)


@app.on_event("startup")
async def startup():
    setup_logging()
    try:
        from app.core.database import init_db
        await init_db()
    except Exception as e:
        logger.warning("Could not initialise database tables: %s", e)

    # Always: seeding is idempotent and the fault taxonomy (TASK_042) needs its rows
    try:
        from app.core.database import AsyncSessionLocal
        from app.core.seed_data import seed_reference_data
        async with AsyncSessionLocal() as session:
            await seed_reference_data(session)
            logger.info("Reference data seeded")
    except Exception as e:
        logger.warning("Could not seed reference data: %s", e)

    from app.workers.detection_worker import register_detection_worker
    register_detection_worker(bus)
    logger.info("Detection worker registered")

    from app.workers.valuation_worker import register_valuation_worker
    register_valuation_worker(bus)
    logger.info("Valuation worker registered")
    from app.workers.estimation_worker import register_estimation_worker
    register_estimation_worker(bus)
    logger.info("Estimation worker registered")

    from app.workers.scoring_worker import register_scoring_worker
    register_scoring_worker(bus)
    logger.info("Scoring worker registered")

    from app.workers.ingestion_worker import start_ingestion_worker
    asyncio.create_task(start_ingestion_worker(bus))
    logger.info("Ingestion worker scheduled")

    asyncio.create_task(sold_tracker_loop())
    logger.info("Sold tracker scheduled (daily %02d:00 UTC)", SOLD_TRACKER_HOUR_UTC)
