"""Unit tests for `get_next_concert`."""

from datetime import datetime, timedelta, timezone
from decimal import Decimal

from src.models import Concert, ConcertStatus
from src.services.concert_service import get_next_concert
from tests.fixtures.dashboard_fixtures import create_tour, create_venues

REFERENCE_TIME = datetime(2026, 6, 1, 12, 0, 0, tzinfo=timezone.utc)
NAIVE_REFERENCE_TIME = REFERENCE_TIME.replace(tzinfo=None)


def _make_tour(db_session):
    """Persist and return a `Tour` row spanning `REFERENCE_TIME`."""
    return create_tour(
        db_session, "Reunion Tour", "Test Artist",
        (NAIVE_REFERENCE_TIME - timedelta(days=60)).date(),
        (NAIVE_REFERENCE_TIME + timedelta(days=60)).date(),
        "active",
    )


def _make_concert(db_session, tour, venue, date_time, status=None):
    """Persist and return a `Concert` at an exact `date_time`, linked to
    `tour`/`venue` via real foreign keys."""
    concert = Concert(
        tour_id=tour.id,
        venue_id=venue.id,
        date_time=date_time,
        ticket_price=Decimal("50.00"),
        tickets_sold=0,
    )
    if status is not None:
        concert.status = status
    db_session.add(concert)
    db_session.commit()
    db_session.refresh(concert)
    return concert


class TestGetNextConcert:
    """Coverage for `get_next_concert`."""

    def test_returns_soonest_future_concert_with_venue_loaded(self, db_session):
        venue = create_venues(db_session, count=1)[0]
        tour = _make_tour(db_session)

        later = _make_concert(db_session, tour, venue, NAIVE_REFERENCE_TIME + timedelta(days=5))
        soonest = _make_concert(db_session, tour, venue, NAIVE_REFERENCE_TIME + timedelta(hours=1))
        expected_venue_name = venue.name
        db_session.expire_all()

        result = get_next_concert(db_session, now=REFERENCE_TIME)

        assert result.id == soonest.id
        assert result.id != later.id
        assert result.venue.name == expected_venue_name

    def test_excludes_past_concerts(self, db_session):
        venue = create_venues(db_session, count=1)[0]
        tour = _make_tour(db_session)

        _make_concert(db_session, tour, venue, NAIVE_REFERENCE_TIME - timedelta(seconds=1))
        upcoming = _make_concert(db_session, tour, venue, NAIVE_REFERENCE_TIME + timedelta(days=1))

        result = get_next_concert(db_session, now=REFERENCE_TIME)

        assert result.id == upcoming.id

    def test_includes_concert_starting_exactly_now(self, db_session):
        venue = create_venues(db_session, count=1)[0]
        tour = _make_tour(db_session)

        at_now = _make_concert(db_session, tour, venue, NAIVE_REFERENCE_TIME)

        result = get_next_concert(db_session, now=REFERENCE_TIME)

        assert result.id == at_now.id

    def test_skips_cancelled_concert_and_returns_next(self, db_session):
        venue = create_venues(db_session, count=1)[0]
        tour = _make_tour(db_session)

        cancelled = _make_concert(
            db_session, tour, venue, NAIVE_REFERENCE_TIME + timedelta(hours=1),
            status=ConcertStatus.cancelled,
        )
        next_up = _make_concert(db_session, tour, venue, NAIVE_REFERENCE_TIME + timedelta(days=1))

        result = get_next_concert(db_session, now=REFERENCE_TIME)

        assert result.id == next_up.id
        assert result.id != cancelled.id

    def test_returns_none_when_no_candidate(self, db_session):
        assert get_next_concert(db_session, now=REFERENCE_TIME) is None

        venue = create_venues(db_session, count=1)[0]
        tour = _make_tour(db_session)
        _make_concert(db_session, tour, venue, NAIVE_REFERENCE_TIME - timedelta(days=1))
        _make_concert(
            db_session, tour, venue, NAIVE_REFERENCE_TIME + timedelta(days=1),
            status=ConcertStatus.cancelled,
        )

        assert get_next_concert(db_session, now=REFERENCE_TIME) is None
