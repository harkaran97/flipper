"""listings.fault_detection — "ai" or "keyword" (AI unavailable; redo with /redetect-keyword)

Revision ID: 019
Revises: 018
Create Date: 2026-12-14

Idempotent: ADD COLUMN IF NOT EXISTS (CLAUDE.md migration rules). Nullable, no
default: existing rows stay NULL. Does not touch the opportunities table.
"""
from typing import Sequence, Union

from alembic import op

revision: str = "019"
down_revision: Union[str, None] = "018"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute("ALTER TABLE listings ADD COLUMN IF NOT EXISTS fault_detection VARCHAR(20)")
    op.execute(
        "CREATE INDEX IF NOT EXISTS ix_listings_fault_detection ON listings (fault_detection) "
        "WHERE fault_detection = 'keyword'"
    )


def downgrade() -> None:
    # Never drop columns without written approval (CLAUDE.md); the index alone is safe to drop
    op.execute("DROP INDEX IF EXISTS ix_listings_fault_detection")
