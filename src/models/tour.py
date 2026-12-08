"""SQLAlchemy model for Tour entity."""

import enum

from sqlalchemy import Column, Integer, String, Date, Text
from sqlalchemy.orm import validates

from ..database import Base

TOUR_NAME_MAX_LENGTH = 120


class TourStatus(str, enum.Enum):
    """Valid values for `Tour.status`, used for query-parameter validation.

    The single source of truth for Tour's planned/active/completed
    lifecycle values: `src.schemas.tour.TourStatus` re-exports this enum
    rather than duplicating the string literals. `Tour.status` stays a
    plain string column rather than a DB-level enum because it also holds
    "cancelled" (set directly by the cancel/uncancel tour flow - see
    `CANCELLED_TOUR_STATUS` in `src/services/tour_service.py`), which is
    deliberately not a member of this enum.
    """

    PLANNED = "planned"
    ACTIVE = "active"
    COMPLETED = "completed"


class Tour(Base):
    """Tour database model."""

    __tablename__ = "tours"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(TOUR_NAME_MAX_LENGTH), nullable=False)
    artist = Column(String(100), nullable=False)
    start_date = Column(Date, nullable=False)
    end_date = Column(Date, nullable=False)
    description = Column(Text, nullable=True)
    status = Column(String(50), nullable=True, default=TourStatus.PLANNED.value)

    @validates("name")
    def validate_name(self, key, value):
        """Reject an empty/whitespace-only or over-long name, mirroring
        `Venue.validate_name`/`Artist.validate_name`."""
        if value is None or not value.strip():
            raise ValueError("name must not be empty or whitespace")
        if len(value) > TOUR_NAME_MAX_LENGTH:
            raise ValueError(f"name must not exceed {TOUR_NAME_MAX_LENGTH} characters")
        return value
