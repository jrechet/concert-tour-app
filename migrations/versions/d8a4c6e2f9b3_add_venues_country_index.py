"""add index on venues.country

`venues` predates Alembic (see migrations/env.py) and, like the (name, city)
unique constraint in `e6f0a9c3b4d7`, may already have this index by the time
this migration runs: now that `Venue.country` declares `index=True`
(`src/models/venue.py`), any database bootstrapped via
`Base.metadata.create_all` (the app's normal startup path) already has it.
Both cases - a deployment that already has the index and one that doesn't -
are handled here so this is a no-op on the former and additive on the
latter.

Revision ID: d8a4c6e2f9b3
Revises: 9b1e4f7a2c6d
Create Date: 2026-12-04 00:00:00.000000

"""
from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision = "d8a4c6e2f9b3"
down_revision = "9b1e4f7a2c6d"
branch_labels = None
depends_on = None

_INDEX_NAME = "ix_venues_country"


def _existing_index_names(bind):
    inspector = sa.inspect(bind)
    return {ix["name"] for ix in inspector.get_indexes("venues")}


def upgrade() -> None:
    bind = op.get_bind()
    if _INDEX_NAME not in _existing_index_names(bind):
        op.create_index(_INDEX_NAME, "venues", ["country"])


def downgrade() -> None:
    bind = op.get_bind()
    if _INDEX_NAME in _existing_index_names(bind):
        op.drop_index(_INDEX_NAME, table_name="venues")
