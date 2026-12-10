"""
comparable_listing.py

Every clean comparable car for sale Flipper has seen (eBay or LinkUp), upserted
by URL. The start of Flipper's own asking-price index: later valuations can be
read from here with no API call.
"""
import uuid
from datetime import datetime

from sqlalchemy import Boolean, Integer, String, Text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class ComparableListing(Base):
    __tablename__ = "comparable_listings"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    url: Mapped[str] = mapped_column(Text, unique=True, nullable=False)
    source: Mapped[str] = mapped_column(String(100), nullable=False)
    title: Mapped[str] = mapped_column(Text, nullable=False)
    price_pence: Mapped[int] = mapped_column(Integer, nullable=False)
    year: Mapped[int | None] = mapped_column(Integer, nullable=True)
    mileage: Mapped[int | None] = mapped_column(Integer, nullable=True)
    make: Mapped[str | None] = mapped_column(String(100), nullable=True)
    model: Mapped[str | None] = mapped_column(String(100), nullable=True)
    # Spec (TASK_042, migration 017) — from eBay item specifics or the LinkUp snippet
    engine_cc: Mapped[int | None] = mapped_column(Integer, nullable=True)
    fuel: Mapped[str | None] = mapped_column(String(20), nullable=True)
    transmission: Mapped[str | None] = mapped_column(String(20), nullable=True)
    variant: Mapped[str | None] = mapped_column(String(50), nullable=True)
    performance: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    details_fetched_at: Mapped[datetime | None] = mapped_column(nullable=True)  # eBay item specifics read
    first_seen_at: Mapped[datetime] = mapped_column(default=datetime.utcnow, nullable=False)
    seen_at: Mapped[datetime] = mapped_column(default=datetime.utcnow, nullable=False)
