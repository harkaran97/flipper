"""
status.py

GET /status — when Flipper last fetched listings from eBay, for the web app's
"Checked eBay today at 9:02" line. Measured from the database (newest stored
listing), so it survives restarts and counts manual polls too.
"""
from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_session
from app.models.listing import Listing

router = APIRouter()


@router.get("/status")
async def get_status(session: AsyncSession = Depends(get_session)) -> dict:
    result = await session.execute(select(func.max(Listing.created_at)))
    last_checked = result.scalar_one_or_none()
    return {
        # created_at is stored as naive UTC
        "last_checked_at": last_checked.isoformat() + "Z" if last_checked else None,
    }
