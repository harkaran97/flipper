"""
valuation_index.py

Flipper's monthly valuation index (TASK_042 W1): one row per EQUIVALENT
(make · model · variant · engine · fuel · transmission · year — see
services/equivalents.py). Holds the clean comparables snapshot (spec, mileage,
source, url, price) the equivalent was valued from, so a car whose equivalent
has a row fresher than settings.valuation_index_days is valued with no API calls.
"""
import uuid
from datetime import datetime

from sqlalchemy import JSON, Integer, String, Text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class ValuationIndex(Base):
    __tablename__ = "valuation_index"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    equivalent_key: Mapped[str] = mapped_column(Text, unique=True, nullable=False)
    make: Mapped[str | None] = mapped_column(String(100), nullable=True)
    model: Mapped[str | None] = mapped_column(String(100), nullable=True)
    year: Mapped[int | None] = mapped_column(Integer, nullable=True)
    spec_json: Mapped[dict | None] = mapped_column(JSON, nullable=True)          # the equivalent's Spec
    comparables_json: Mapped[list | None] = mapped_column(JSON, nullable=True)   # Comparable.as_dict() list
    ignored_json: Mapped[dict | None] = mapped_column(JSON, nullable=True)       # reason key → count
    median_asking_pence: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    widening_step: Mapped[str | None] = mapped_column(String(30), nullable=True)
    comp_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    refreshed_at: Mapped[datetime] = mapped_column(default=datetime.utcnow, nullable=False)
