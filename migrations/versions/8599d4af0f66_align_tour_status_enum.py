"""align tours.status enum values with TourStatus

`tours` predates Alembic (see `migrations/env.py`), so its `status` column
was never created here. This documents the column's values at the DB level
to match `TourStatus` (`src/models/tour.py`) character-for-character:
"planned", "active", "completed", lowercase - the known pitfall being a
migration/model casing mismatch (e.g. "PLANNED" vs "planned").

`native_enum=False` and the default `create_constraint=False` (matching
`822d8600f5e7_add_concert_status.py`) mean this does not add a CHECK
constraint: `Tour.status` also holds "cancelled", set directly by the
cancel/uncancel tour flow (`CANCELLED_TOUR_STATUS` in
`src/services/tour_service.py`), which is deliberately not a `TourStatus`
member, so a hard DB-level restriction to just these three values would
break that flow.

Revision ID: 8599d4af0f66
Revises: d8a4c6e2f9b3
Create Date: 2026-12-08 00:00:00.000000

"""
from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision = "8599d4af0f66"
down_revision = "d8a4c6e2f9b3"
branch_labels = None
depends_on = None

tour_status = sa.Enum("planned", "active", "completed", name="tour_status", native_enum=False)


def upgrade() -> None:
    with op.batch_alter_table("tours") as batch_op:
        batch_op.alter_column(
            "status",
            existing_type=sa.String(length=50),
            type_=tour_status,
            existing_nullable=True,
        )


def downgrade() -> None:
    with op.batch_alter_table("tours") as batch_op:
        batch_op.alter_column(
            "status",
            existing_type=tour_status,
            type_=sa.String(length=50),
            existing_nullable=True,
        )
