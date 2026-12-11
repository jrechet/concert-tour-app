"""Model-level tests for `Concert.cancel()` (src/models/concert.py).

Fixtures persist a real `Tour`/`Venue` through the ORM (via
`tests/fixtures/dashboard_fixtures.py`) and reference `tour_id`/`venue_id`
through the relationship, rather than a hardcoded id like `tour_id=1`.
"""

from datetime import datetime, timedelta

import pytest

from src.models import Concert, ConcertStatus
from src.models.exceptions import ConcertAlreadyCancelledError
from tests.fixtures.dashboard_fixtures import create_tour, create_venues


def _make_concert(db_session, **kwargs):
    tour = create_tour(
        db_session,
        name="Cancellation Tour",
        artist="Test Artist",
        start_date=(datetime.now() - timedelta(days=1)).date(),
        end_date=(datetime.now() + timedelta(days=90)).date(),
        status="active",
    )
    venue = create_venues(db_session, count=1)[0]
    concert = Concert(
        tour_id=tour.id,
        venue_id=venue.id,
        date_time=datetime.now() + timedelta(days=5),
        ticket_price="50.00",
        **kwargs,
    )
    db_session.add(concert)
    db_session.commit()
    db_session.refresh(concert)
    return concert


class TestCancel:
    def test_cancel_with_reason_sets_status_reason_and_cancelled_at(self, db_session):
        concert = _make_concert(db_session)

        concert.cancel("Artist illness")
        db_session.commit()
        db_session.refresh(concert)

        assert concert.status == ConcertStatus.cancelled
        assert concert.cancellation_reason == "Artist illness"
        assert concert.cancelled_at is not None

    def test_cancel_with_empty_reason_raises(self, db_session):
        concert = _make_concert(db_session)

        with pytest.raises(ValueError):
            concert.cancel("")

    def test_cancel_with_whitespace_only_reason_raises(self, db_session):
        concert = _make_concert(db_session)

        with pytest.raises(ValueError):
            concert.cancel("   ")

    def test_cancel_with_none_reason_raises(self, db_session):
        concert = _make_concert(db_session)

        with pytest.raises(ValueError):
            concert.cancel(None)

    def test_cancelling_an_already_cancelled_concert_raises(self, db_session):
        concert = _make_concert(db_session)
        concert.cancel("Weather")
        db_session.commit()

        with pytest.raises(ConcertAlreadyCancelledError):
            concert.cancel("Second reason")

    def test_failed_cancel_leaves_concert_untouched(self, db_session):
        concert = _make_concert(db_session)

        with pytest.raises(ValueError):
            concert.cancel("   ")

        assert concert.status == ConcertStatus.scheduled
        assert concert.cancellation_reason is None
        assert concert.cancelled_at is None
