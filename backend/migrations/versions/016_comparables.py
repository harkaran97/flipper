"""comparable_listings table + market_values.comparables_json

Revision ID: 016
Revises: 015
Create Date: 2026-12-02

Idempotent: CREATE TABLE / ADD COLUMN IF NOT EXISTS (CLAUDE.md migration rules).
Does not touch the opportunities table.
"""
from typing import Sequence, Union

from alembic import op

revision: str = "016"
down_revision: Union[str, None] = "015"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute("""
        CREATE TABLE IF NOT EXISTS comparable_listings (
            id UUID PRIMARY KEY,
            url TEXT NOT NULL UNIQUE,
            source VARCHAR(100) NOT NULL,
            title TEXT NOT NULL,
            price_pence INTEGER NOT NULL,
            year INTEGER,
            mileage INTEGER,
            make VARCHAR(100),
            model VARCHAR(100),
            first_seen_at TIMESTAMP WITHOUT TIME ZONE NOT NULL,
            seen_at TIMESTAMP WITHOUT TIME ZONE NOT NULL
        )
    """)
    op.execute("CREATE INDEX IF NOT EXISTS ix_comparable_listings_make_model_year "
               "ON comparable_listings (make, model, year)")
    op.execute("ALTER TABLE market_values ADD COLUMN IF NOT EXISTS comparables_json JSON")


def downgrade() -> None:
    op.execute("ALTER TABLE market_values DROP COLUMN IF EXISTS comparables_json")
    op.execute("DROP INDEX IF EXISTS ix_comparable_listings_make_model_year")
