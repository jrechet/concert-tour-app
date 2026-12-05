"""Unit tests for `get_tour_revenue`, independent of the HTTP layer."""

from datetime import datetime, timedelta
from decimal import Decimal

from src.models import Concert, ConcertStatus
from src.schemas.tour import TourRevenueReport
from src.services.revenue_service import get_tour_revenue
from tests.fixtures.dashboard_fixtures import create_tour, create_venues

BASE_TIME = datetime(2024, 6, 15, 20, 0, 0)


def _add_concert(
    db_session,
    tour,
    venue,
    day_offset=0,
    ticket_price="50.00",
    tickets_sold=0,
    status=ConcertStatus.scheduled,
):
    """Persist a `Concert` linked to a real tour/venue, with an explicit
    `status`, bypassing the `is_cancelled`-only fixture helper so tests
    can exercise the status-enum-driven exclusion directly."""
    concert = Concert(
        tour_id=tour.id,
        venue_id=venue.id,
        date_time=BASE_TIME + timedelta(days=day_offset),
        ticket_price=Decimal(ticket_price) if ticket_price is not None else None,
        tickets_sold=tickets_sold,
        status=status,
        is_cancelled=(status == ConcertStatus.cancelled),
        cancellation_reason="Artist illness" if status == ConcertStatus.cancelled else None,
    )
    db_session.add(concert)
    db_session.commit()
    db_session.refresh(concert)
    return concert


class TestGetTourRevenue:
    """Coverage for `get_tour_revenue`."""

    def test_multiple_concerts_sum_price_times_sold(self, db_session):
        venues = create_venues(db_session, count=2)
        tour = create_tour(
            db_session, "Neon Skyline World Tour", "Aurora Belle",
            BASE_TIME.date(), BASE_TIME.date(), "active",
        )
        _add_concert(db_session, tour, venues[0], ticket_price="80.00", tickets_sold=100)
        _add_concert(db_session, tour, venues[1], ticket_price="120.00", tickets_sold=50)

        result = get_tour_revenue(db_session, tour.id)

        assert isinstance(result, TourRevenueReport)
        assert result.tour_id == tour.id
        assert result.total_revenue == Decimal("14000.00")
        assert result.concerts_counted == 2

    def test_cancelled_concert_excluded_from_sum_and_count(self, db_session):
        venues = create_venues(db_session, count=2)
        tour = create_tour(
            db_session, "Neon Skyline World Tour", "Aurora Belle",
            BASE_TIME.date(), BASE_TIME.date(), "active",
        )
        _add_concert(db_session, tour, venues[0], ticket_price="80.00", tickets_sold=100)
        _add_concert(
            db_session, tour, venues[1], ticket_price="120.00", tickets_sold=50,
            status=ConcertStatus.cancelled,
        )

        result = get_tour_revenue(db_session, tour.id)

        assert result.total_revenue == Decimal("8000.00")
        assert result.concerts_counted == 1

    def test_tour_with_zero_concerts_returns_zero_and_zero(self, db_session):
        tour = create_tour(
            db_session, "Unannounced Tour", "TBD Collective",
            BASE_TIME.date(), BASE_TIME.date(), "planned",
        )

        result = get_tour_revenue(db_session, tour.id)

        assert result is not None
        assert result.total_revenue == Decimal("0.00")
        assert result.concerts_counted == 0

    def test_only_cancelled_concert_returns_zero_and_zero(self, db_session):
        venues = create_venues(db_session, count=1)
        tour = create_tour(
            db_session, "Grounded Tour", "Vela Ashford",
            BASE_TIME.date(), BASE_TIME.date(), "cancelled",
        )
        _add_concert(
            db_session, tour, venues[0], ticket_price="80.00", tickets_sold=5000,
            status=ConcertStatus.cancelled,
        )

        result = get_tour_revenue(db_session, tour.id)

        assert result.total_revenue == Decimal("0.00")
        assert result.concerts_counted == 0

    def test_null_ticket_price_counts_as_zero_but_is_counted(self, db_session):
        venues = create_venues(db_session, count=1)
        tour = create_tour(
            db_session, "Grounded Tour", "Vela Ashford",
            BASE_TIME.date(), BASE_TIME.date(), "planned",
        )
        _add_concert(db_session, tour, venues[0], ticket_price=None, tickets_sold=5000)

        result = get_tour_revenue(db_session, tour.id)

        assert result.total_revenue == Decimal("0.00")
        assert result.concerts_counted == 1

    def test_null_tickets_sold_counts_as_zero_but_is_counted(self, db_session):
        venues = create_venues(db_session, count=1)
        tour = create_tour(
            db_session, "Grounded Tour", "Vela Ashford",
            BASE_TIME.date(), BASE_TIME.date(), "planned",
        )
        _add_concert(db_session, tour, venues[0], ticket_price="80.00", tickets_sold=None)

        result = get_tour_revenue(db_session, tour.id)

        assert result.total_revenue == Decimal("0.00")
        assert result.concerts_counted == 1

    def test_unknown_tour_id_returns_none(self, db_session):
        assert get_tour_revenue(db_session, 999999) is None
