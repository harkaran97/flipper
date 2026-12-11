"""
sold_observation.py

Flipper's sold-price index (migration 018). One row per listing URL that Flipper
tracks to its end:

- eBay Marketplace Insights sales (source "ebay_insights", end_reason "sold",
  sold_price_pence set) — real sold prices.
- Comparable cars for sale that Flipper saw repeatedly (synced from
  comparable_listings by services/sold_tracker.py) and that later disappeared.
  end_reason says what the disappearance means: "ended_probably_sold",
  "ended_unsold" or "relisted"; NULL while the listing is still live.

last_asking_pence is always an ASKING price — never call it a sold price;
services/sold_tracker.estimate_sale_price() converts it.
"""
import uuid
from datetime import datetime

from sqlalchemy import Boolean, Float, Integer, String, Text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class SoldObservationRecord(Base):
    __tablename__ = "sold_observations"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    url: Mapped[str] = mapped_column(Text, unique=True, nullable=False)
    source: Mapped[str] = mapped_column(String(100), nullable=False)   # ebay | linkup | ebay_insights
    item_id: Mapped[str | None] = mapped_column(String(100), nullable=True)
    title: Mapped[str] = mapped_column(Text, nullable=False)
    make: Mapped[str | None] = mapped_column(String(100), nullable=True)
    model: Mapped[str | None] = mapped_column(String(100), nullable=True)
    year: Mapped[int | None] = mapped_column(Integer, nullable=True)
    mileage: Mapped[int | None] = mapped_column(Integer, nullable=True)
    engine_cc: Mapped[int | None] = mapped_column(Integer, nullable=True)
    fuel: Mapped[str | None] = mapped_column(String(20), nullable=True)
    transmission: Mapped[str | None] = mapped_column(String(20), nullable=True)
    variant: Mapped[str | None] = mapped_column(String(50), nullable=True)
    performance: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    first_asking_pence: Mapped[int | None] = mapped_column(Integer, nullable=True)
    last_asking_pence: Mapped[int | None] = mapped_column(Integer, nullable=True)
    sold_price_pence: Mapped[int | None] = mapped_column(Integer, nullable=True)  # Insights only
    times_seen: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    price_drops: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    first_seen_at: Mapped[datetime] = mapped_column(default=datetime.utcnow, nullable=False)
    last_seen_at: Mapped[datetime] = mapped_column(default=datetime.utcnow, nullable=False)
    ended_at: Mapped[datetime | None] = mapped_column(nullable=True)
    end_reason: Mapped[str | None] = mapped_column(String(30), nullable=True)
    relisted_as_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    days_listed: Mapped[int | None] = mapped_column(Integer, nullable=True)
    confidence: Mapped[float | None] = mapped_column(Float, nullable=True)
    verified_at: Mapped[datetime | None] = mapped_column(nullable=True)   # eBay getItem checked
    updated_at: Mapped[datetime] = mapped_column(default=datetime.utcnow, nullable=False)
