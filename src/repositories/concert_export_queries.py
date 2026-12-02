"""Read-only query for the concert CSV export.

Collects every column the export needs - date, city, venue name, and tour
name - in a single query via explicit `LEFT OUTER JOIN`s against `Venue`
and `Tour`, so the export endpoint never has to build these joins (or walk
ORM relationships) itself.
"""

from dataclasses import dataclass
from datetime import date
from typing import List

from sqlalchemy.orm import Session

from ..models import Concert, Tour, Venue


@dataclass(frozen=True)
class ConcertExportRow:
    """One flattened row for the concert CSV export."""

    date: date
    city: str
    venue: str
    tour: str


def fetch_concert_export_rows(db: Session) -> List[ConcertExportRow]:
    """Return one `ConcertExportRow` per concert, ordered by `Concert.date`
    ascending with `Concert.id` as a stable tiebreak.

    `Venue` and `Tour` are joined with `LEFT OUTER JOIN` rather than relied
    on as ORM relationships, so a concert whose venue or tour row is
    missing is still returned, with `city`/`venue`/`tour` mapped to `""`
    instead of `None`. Returns `[]` when there are no concerts.
    """
    rows = (
        db.query(
            Concert.date_time,
            Venue.city,
            Venue.name,
            Tour.name,
        )
        .outerjoin(Venue, Concert.venue_id == Venue.id)
        .outerjoin(Tour, Concert.tour_id == Tour.id)
        .order_by(Concert.date_time.asc(), Concert.id.asc())
        .all()
    )
    return [
        ConcertExportRow(
            date=date_time.date(),
            city=city or "",
            venue=venue_name or "",
            tour=tour_name or "",
        )
        for date_time, city, venue_name, tour_name in rows
    ]
