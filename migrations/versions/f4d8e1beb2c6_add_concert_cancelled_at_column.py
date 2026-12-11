"""add concert cancelled_at column

`status` ("scheduled"/"cancelled") and `cancellation_reason` already exist
on `concerts` (see `822d8600f5e7_add_concert_status.py` and
`c4d8e2f1a6b3_add_concert_cancellation_fields.py`); this migration adds the
one new column `Concert.cancel()` (src/models/concert.py) needs: a nullable
`cancelled_at` timestamp.

Revision ID: f4d8e1beb2c6
Revises: 8599d4af0f66
Create Date: 2026-12-11 00:00:00.000000

"""
from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision = "f4d8e1beb2c6"
down_revision = "8599d4af0f66"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "concerts",
        sa.Column("cancelled_at", sa.DateTime(), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("concerts", "cancelled_at")
