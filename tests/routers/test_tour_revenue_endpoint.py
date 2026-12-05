"""Tests for `GET /api/v1/tours/{tour_id}/revenue`."""

from datetime import datetime, timedelta
from decimal import Decimal

from src.models import Concert, ConcertStatus
from tests.fixtures.dashboard_fixtures import create_concert, create_tour, create_venues

BASE_TIME = datetime(2024, 6, 15, 20, 0, 0)


def _add_cancelled_concert(db_session, tour, venue, day_offset, ticket_price, tickets_sold):
    """Persist a `Concert` whose `status` is `ConcertStatus.cancelled`.

    `create_concert` only sets `is_cancelled`, which the revenue query does
    not filter on, so a concert meant to be excluded from the totals needs
    its `status` set explicitly.
    """
    concert = Concert(
        tour_id=tour.id,
        venue_id=venue.id,
        date_time=BASE_TIME + timedelta(days=day_offset),
        ticket_price=Decimal(ticket_price),
        tickets_sold=tickets_sold,
        status=ConcertStatus.cancelled,
        is_cancelled=True,
        cancellation_reason="Artist illness",
    )
    db_session.add(concert)
    db_session.commit()
    return concert


class TestTourRevenueEndpoint:
    """Coverage for the tour revenue endpoint."""

    def test_revenue_for_tour_with_concerts(self, client, db_session):
        venues = create_venues(db_session, count=2)
        tour = create_tour(
            db_session, "Neon Skyline World Tour", "Aurora Belle",
            BASE_TIME.date(), BASE_TIME.date(), "active",
        )
        create_concert(
            db_session, tour, venues[0], day_offset=0, ticket_price="80.00",
            base_time=BASE_TIME, tickets_sold=100,
        )
        create_concert(
            db_session, tour, venues[1], day_offset=1, ticket_price="120.00",
            base_time=BASE_TIME, tickets_sold=50,
        )

        response = client.get(f"/api/v1/tours/{tour.id}/revenue")

        assert response.status_code == 200
        assert response.json() == {
            "tour_id": tour.id,
            "total_revenue": "14000.00",
            "concerts_counted": 2,
        }

    def test_revenue_for_tour_with_no_concerts(self, client, empty_tour):
        tour = empty_tour["tour"]

        response = client.get(f"/api/v1/tours/{tour.id}/revenue")

        assert response.status_code == 200
        assert response.json() == {
            "tour_id": tour.id,
            "total_revenue": "0.00",
            "concerts_counted": 0,
        }

    def test_cancelled_concert_excluded_from_revenue_and_count(self, client, db_session):
        venues = create_venues(db_session, count=2)
        tour = create_tour(
            db_session, "Neon Skyline World Tour", "Aurora Belle",
            BASE_TIME.date(), BASE_TIME.date(), "active",
        )
        create_concert(
            db_session, tour, venues[0], day_offset=0, ticket_price="80.00",
            base_time=BASE_TIME, tickets_sold=100,
        )
        _add_cancelled_concert(
            db_session, tour, venues[1], day_offset=1, ticket_price="999.00", tickets_sold=200,
        )

        response = client.get(f"/api/v1/tours/{tour.id}/revenue")

        assert response.status_code == 200
        assert response.json() == {
            "tour_id": tour.id,
            "total_revenue": "8000.00",
            "concerts_counted": 1,
        }

    def test_revenue_not_found_for_unknown_tour(self, client):
        response = client.get("/api/v1/tours/999999/revenue")

        assert response.status_code == 404
        assert response.json() == {"detail": "Tour not found"}

    def test_revenue_rejects_non_integer_tour_id(self, client):
        response = client.get("/api/v1/tours/not-an-id/revenue")

        assert response.status_code == 422
