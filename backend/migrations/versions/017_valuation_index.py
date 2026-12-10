"""valuation_index table + spec columns on comparable_listings (TASK_042 W1)

Revision ID: 017
Revises: 016
Create Date: 2026-12-10

Idempotent: CREATE TABLE / INDEX / ADD COLUMN IF NOT EXISTS (CLAUDE.md migration rules).
Brand-new table plus nullable columns only. Does not touch the opportunities table.
"""
from typing import Sequence, Union

from alembic import op

revision: str = "017"
down_revision: Union[str, None] = "016"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute("""
        CREATE TABLE IF NOT EXISTS valuation_index (
            id UUID PRIMARY KEY,
            equivalent_key TEXT NOT NULL UNIQUE,
            make VARCHAR(100),
            model VARCHAR(100),
            year INTEGER,
            spec_json JSON,
            comparables_json JSON,
            ignored_json JSON,
            median_asking_pence INTEGER NOT NULL DEFAULT 0,
            widening_step VARCHAR(30),
            comp_count INTEGER NOT NULL DEFAULT 0,
            refreshed_at TIMESTAMP WITHOUT TIME ZONE NOT NULL
        )
    """)
    op.execute("CREATE INDEX IF NOT EXISTS ix_valuation_index_make_model_year "
               "ON valuation_index (make, model, year)")
    op.execute("ALTER TABLE comparable_listings ADD COLUMN IF NOT EXISTS engine_cc INTEGER")
    op.execute("ALTER TABLE comparable_listings ADD COLUMN IF NOT EXISTS fuel VARCHAR(20)")
    op.execute("ALTER TABLE comparable_listings ADD COLUMN IF NOT EXISTS transmission VARCHAR(20)")
    op.execute("ALTER TABLE comparable_listings ADD COLUMN IF NOT EXISTS variant VARCHAR(50)")
    op.execute("ALTER TABLE comparable_listings ADD COLUMN IF NOT EXISTS performance BOOLEAN")
    op.execute("ALTER TABLE comparable_listings ADD COLUMN IF NOT EXISTS details_fetched_at "
               "TIMESTAMP WITHOUT TIME ZONE")


def downgrade() -> None:
    op.execute("DROP INDEX IF EXISTS ix_valuation_index_make_model_year")
    for col in ("details_fetched_at", "performance", "variant", "transmission", "fuel", "engine_cc"):
        op.execute(f"ALTER TABLE comparable_listings DROP COLUMN IF EXISTS {col}")
