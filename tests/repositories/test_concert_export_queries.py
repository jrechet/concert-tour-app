"""Unit tests for `fetch_concert_export_rows`.

Concerts are created through real ORM fixtures (`create_venues`/`create_tour`/
`create_concert`), so every `Concert.venue_id`/`Concert.tour_id` is a real id
from a committed row rather than a hardcoded literal like `venue_id=1`.
"""

from datetime import datetime

from sqlalchemy import text

from src.repositories.concert_export_queries import ConcertExportRow, fetch_concert_export_rows
from tests.fixtures.dashboard_fixtures import create_concert, create_tour, create_venues

BASE_TIME = datetime(2024, 6, 15, 20, 0, 0)


def _seed_one_concert(db_session):
    venue = create_venues(db_session, count=1)[0]
    tour = create_tour(
        db_session, "Neon Skyline World Tour", "Aurora Belle",
        BASE_TIME.date(), BASE_TIME.date(), "active",
    )
    concert = create_concert(db_session, tour, venue, day_offset=0, ticket_price="50.00", base_time=BASE_TIME)
    return concert, venue, tour


class TestFetchConcertExportRows:
    """Coverage for `src.repositories.concert_export_queries.fetch_concert_export_rows`."""

    def test_returns_one_row_per_concert_with_city_venue_and_tour(self, db_session):
        _, venue, tour = _seed_one_concert(db_session)

        rows = fetch_concert_export_rows(db_session)

        assert rows == [
            ConcertExportRow(date=BASE_TIME.date(), city=venue.city, venue=venue.name, tour=tour.name)
        ]

    def test_returns_empty_list_when_no_concerts(self, db_session):
        assert fetch_concert_export_rows(db_session) == []

    def test_rows_are_ordered_by_date_then_id(self, db_session):
        venues = create_venues(db_session, count=2)
        tour = create_tour(
            db_session, "Pagination Tour", "Test Artist",
            BASE_TIME.date(), BASE_TIME.date(), "active",
        )
        later = create_concert(db_session, tour, venues[0], day_offset=5, ticket_price="50.00", base_time=BASE_TIME)
        earlier = create_concert(db_session, tour, venues[1], day_offset=-5, ticket_price="50.00", base_time=BASE_TIME)
        same_day_first = create_concert(
            db_session, tour, venues[0], day_offset=0, ticket_price="50.00", base_time=BASE_TIME
        )
        same_day_second = create_concert(
            db_session, tour, venues[1], day_offset=0, ticket_price="50.00", base_time=BASE_TIME
        )

        rows = fetch_concert_export_rows(db_session)

        assert [row.date for row in rows] == [
            earlier.date_time.date(),
            same_day_first.date_time.date(),
            same_day_second.date_time.date(),
            later.date_time.date(),
        ]
        assert [row.venue for row in rows] == [
            venues[1].name,
            venues[0].name,
            venues[1].name,
            venues[0].name,
        ]

    def test_missing_optional_relation_yields_empty_string(self, db_session):
        concert, venue, tour = _seed_one_concert(db_session)

        # Bypass the ORM to remove the referenced tour row while leaving
        # `concert.tour_id` pointing at it, so the `LEFT OUTER JOIN` finds
        # no matching `Tour` row without requiring a nullable `tour_id`
        # column.
        db_session.execute(text("DELETE FROM tours WHERE id = :id"), {"id": tour.id})
        db_session.commit()

        rows = fetch_concert_export_rows(db_session)

        assert rows == [
            ConcertExportRow(date=concert.date_time.date(), city=venue.city, venue=venue.name, tour="")
        ]
