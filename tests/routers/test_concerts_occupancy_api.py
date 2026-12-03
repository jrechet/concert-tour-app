"""Tests for `GET /api/v1/concerts/{concert_id}/occupancy`: known and
unknown venue capacity, zero tickets sold, the unknown-concert 404, and
the non-integer-id 422 (framework validation)."""

from datetime import datetime

from tests.fixtures.dashboard_fixtures import create_concert, create_tour, create_venues

BASE_TIME = datetime(2026, 11, 1, 20, 0, 0)


def _build_concert(db_session, tickets_sold=0, capacity=20000):
    venue = create_venues(db_session, count=1)[0]
    venue.capacity = capacity
    db_session.commit()
    tour = create_tour(
        db_session,
        name="Test Tour",
        artist="Test Artist",
        start_date=BASE_TIME.date(),
        end_date=BASE_TIME.date(),
        status="planned",
    )
    return create_concert(
        db_session, tour, venue, day_offset=0, ticket_price="50.00",
        base_time=BASE_TIME, tickets_sold=tickets_sold,
    )


def test_occupancy_with_known_capacity(client, db_session):
    concert = _build_concert(db_session, tickets_sold=15000, capacity=20000)

    response = client.get(f"/api/v1/concerts/{concert.id}/occupancy")

    assert response.status_code == 200
    assert response.json() == {
        "concert_id": concert.id,
        "tickets_sold": 15000,
        "capacity": 20000,
        "percentage_sold": 75.0,
    }


def test_occupancy_with_unknown_capacity_returns_null_percentage(client, db_session):
    concert = _build_concert(db_session, tickets_sold=500, capacity=None)

    response = client.get(f"/api/v1/concerts/{concert.id}/occupancy")

    assert response.status_code == 200
    assert response.json() == {
        "concert_id": concert.id,
        "tickets_sold": 500,
        "capacity": None,
        "percentage_sold": None,
    }


def test_occupancy_with_zero_tickets_sold(client, db_session):
    concert = _build_concert(db_session, tickets_sold=0, capacity=20000)

    response = client.get(f"/api/v1/concerts/{concert.id}/occupancy")

    assert response.status_code == 200
    assert response.json() == {
        "concert_id": concert.id,
        "tickets_sold": 0,
        "capacity": 20000,
        "percentage_sold": 0.0,
    }


def test_occupancy_for_unknown_concert_returns_404(client):
    response = client.get("/api/v1/concerts/999999/occupancy")

    assert response.status_code == 404
    assert response.json()["detail"] == "Concert not found"


def test_occupancy_with_non_integer_id_returns_422(client):
    response = client.get("/api/v1/concerts/not-an-id/occupancy")

    assert response.status_code == 422
