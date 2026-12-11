"""sold_observations table (sold-price index: eBay Insights sales + delisting tracker)

Revision ID: 018
Revises: 017
Create Date: 2026-12-11

Idempotent: CREATE TABLE / INDEX IF NOT EXISTS (CLAUDE.md migration rules).
Brand-new table only. Does not touch the opportunities table or any existing table.
"""
from typing import Sequence, Union

from alembic import op

revision: str = "018"
down_revision: Union[str, None] = "017"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute("""
        CREATE TABLE IF NOT EXISTS sold_observations (
            id UUID PRIMARY KEY,
            url TEXT NOT NULL UNIQUE,
            source VARCHAR(100) NOT NULL,
            item_id VARCHAR(100),
            title TEXT NOT NULL,
            make VARCHAR(100),
            model VARCHAR(100),
            year INTEGER,
            mileage INTEGER,
            engine_cc INTEGER,
            fuel VARCHAR(20),
            transmission VARCHAR(20),
            variant VARCHAR(50),
            performance BOOLEAN,
            first_asking_pence INTEGER,
            last_asking_pence INTEGER,
            sold_price_pence INTEGER,
            times_seen INTEGER NOT NULL DEFAULT 1,
            price_drops INTEGER NOT NULL DEFAULT 0,
            first_seen_at TIMESTAMP WITHOUT TIME ZONE NOT NULL,
            last_seen_at TIMESTAMP WITHOUT TIME ZONE NOT NULL,
            ended_at TIMESTAMP WITHOUT TIME ZONE,
            end_reason VARCHAR(30),
            relisted_as_url TEXT,
            days_listed INTEGER,
            confidence DOUBLE PRECISION,
            verified_at TIMESTAMP WITHOUT TIME ZONE,
            updated_at TIMESTAMP WITHOUT TIME ZONE NOT NULL
        )
    """)
    op.execute("CREATE INDEX IF NOT EXISTS ix_sold_observations_make_model_year "
               "ON sold_observations (make, model, year)")
    op.execute("CREATE INDEX IF NOT EXISTS ix_sold_observations_end_reason "
               "ON sold_observations (end_reason)")


def downgrade() -> None:
    # Intentionally a no-op: CLAUDE.md migration rules forbid dropping tables.
    # The new table is harmless to 017 code.
    pass
