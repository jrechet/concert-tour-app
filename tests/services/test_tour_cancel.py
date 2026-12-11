"""Unit tests for `cancel_tour`, exercising the public service function
only, plus the `TourCancelRequest` schema it's paired with."""

from datetime import datetime, timedelta
from decimal import Decimal

import pytest
from pydantic import ValidationError

from src.models import Concert, ConcertStatus
from src.schemas.tour import TourCancelRequest
from src.services.tour_service import TourNotFoundError, cancel_tour
from tests.fixtures.dashboard_fixtures import create_tour, create_venues

BASE_TIME = datetime(2024, 6, 15, 20, 0, 0)


def _make_concert(
    db_session, tour, venue, day_offset,
    status=ConcertStatus.scheduled, cancellation_reason=None,
):
    """Persist a `Concert` with `status`/`is_cancelled` set consistently,
    linked to a real tour and venue via FK."""
    concert = Concert(
        tour_id=tour.id,
        venue_id=venue.id,
        date_time=BASE_TIME + timedelta(days=day_offset),
        ticket_price=Decimal("80.00"),
        tickets_sold=0,
        status=status,
        is_cancelled=status == ConcertStatus.cancelled,
        cancellation_reason=cancellation_reason,
    )
    db_session.add(concert)
    db_session.commit()
    db_session.refresh(concert)
    return concert


class TestCancelTour:
    """Coverage for the public `cancel_tour` service function."""

    def test_cancels_only_upcoming_non_cancelled_concerts(self, db_session):
        venues = create_venues(db_session, count=3)
        tour = create_tour(
            db_session, "Farewell Tour", "Aurora Belle",
            BASE_TIME.date(), BASE_TIME.date(), "active",
        )
        past = _make_concert(db_session, tour, venues[0], day_offset=-5)
        upcoming = _make_concert(db_session, tour, venues[1], day_offset=5)
        already_cancelled = _make_concert(
            db_session, tour, venues[2], day_offset=3,
            status=ConcertStatus.cancelled, cancellation_reason="Prior reason",
        )

        count = cancel_tour(db_session, tour.id, "Artist illness", reference_time=BASE_TIME)

        assert count == 1

        db_session.refresh(past)
        db_session.refresh(upcoming)
        db_session.refresh(already_cancelled)

        assert past.status == ConcertStatus.scheduled
        assert past.cancellation_reason is None

        assert upcoming.status == ConcertStatus.cancelled
        assert upcoming.cancellation_reason == "Artist illness"

        assert already_cancelled.status == ConcertStatus.cancelled
        assert already_cancelled.cancellation_reason == "Prior reason"

    def test_no_upcoming_concerts_returns_zero_and_changes_nothing(self, db_session):
        venues = create_venues(db_session, count=1)
        tour = create_tour(
            db_session, "Already Over Tour", "Aurora Belle",
            BASE_TIME.date(), BASE_TIME.date(), "completed",
        )
        past = _make_concert(db_session, tour, venues[0], day_offset=-40)

        count = cancel_tour(db_session, tour.id, "Tour ended", reference_time=BASE_TIME)

        assert count == 0
        db_session.refresh(past)
        assert past.status == ConcertStatus.scheduled
        assert past.cancellation_reason is None

    def test_unknown_tour_id_raises_not_found(self, db_session):
        with pytest.raises(TourNotFoundError):
            cancel_tour(db_session, 999, "Artist illness", reference_time=BASE_TIME)


class TestTourCancelRequestSchema:
    """Coverage for the `TourCancelRequest` schema's `reason` validation."""

    def test_missing_reason_rejected(self):
        with pytest.raises(ValidationError):
            TourCancelRequest()

    def test_blank_reason_rejected(self):
        with pytest.raises(ValidationError):
            TourCancelRequest(reason="")

    def test_whitespace_only_reason_rejected(self):
        with pytest.raises(ValidationError):
            TourCancelRequest(reason="   ")
