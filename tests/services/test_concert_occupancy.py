"""Unit tests for `concert_service.get_concert_occupancy`, independently of
the HTTP layer.

Every concert/venue/tour is persisted through real foreign key
relationships via `tests.fixtures.dashboard_fixtures`, never a hardcoded
`venue_id`/`concert_id`.
"""

from datetime import datetime

from src.services.concert_service import get_concert_occupancy
from src.services.concerts_service import refund_tickets
from tests.fixtures.dashboard_fixtures import create_concert, create_tour, create_venues

BASE_TIME = datetime(2026, 6, 15, 20, 0, 0)


def _build_concert(db_session, tickets_sold, capacity):
    venue = create_venues(db_session, count=1)[0]
    venue.capacity = capacity
    db_session.commit()
    tour = create_tour(
        db_session,
        name="Test Tour",
        artist="Test Artist",
        start_date=BASE_TIME.date(),
        end_date=BASE_TIME.date(),
        status="active",
    )
    return create_concert(
        db_session, tour, venue, day_offset=0, ticket_price="50.00",
        base_time=BASE_TIME, tickets_sold=tickets_sold,
    )


def test_known_capacity_returns_correct_percentage(db_session):
    concert = _build_concert(db_session, tickets_sold=50, capacity=200)

    occupancy = get_concert_occupancy(db_session, concert.id)

    assert occupancy.concert_id == concert.id
    assert occupancy.tickets_sold == 50
    assert occupancy.capacity == 200
    assert occupancy.percentage_sold == 25.0


def test_sold_out_concert_returns_full_percentage(db_session):
    concert = _build_concert(db_session, tickets_sold=200, capacity=200)

    occupancy = get_concert_occupancy(db_session, concert.id)

    assert occupancy.tickets_sold == 200
    assert occupancy.capacity == 200
    assert occupancy.percentage_sold == 100.0


def test_zero_tickets_sold_returns_zero_percentage(db_session):
    concert = _build_concert(db_session, tickets_sold=0, capacity=200)

    occupancy = get_concert_occupancy(db_session, concert.id)

    assert occupancy.tickets_sold == 0
    assert occupancy.percentage_sold == 0.0
    assert occupancy.percentage_sold is not None


def test_null_capacity_returns_null_percentage(db_session):
    concert = _build_concert(db_session, tickets_sold=50, capacity=None)

    occupancy = get_concert_occupancy(db_session, concert.id)

    assert occupancy.tickets_sold == 50
    assert occupancy.capacity is None
    assert occupancy.percentage_sold is None


def test_zero_capacity_returns_null_percentage(db_session):
    concert = _build_concert(db_session, tickets_sold=0, capacity=0)

    occupancy = get_concert_occupancy(db_session, concert.id)

    assert occupancy.capacity == 0
    assert occupancy.percentage_sold is None


def test_unknown_concert_id_returns_none(db_session):
    assert get_concert_occupancy(db_session, 999999) is None


def test_refunded_tickets_are_excluded_from_tickets_sold(db_session):
    concert = _build_concert(db_session, tickets_sold=50, capacity=200)

    refund_tickets(concert.id, 20, db_session)

    occupancy = get_concert_occupancy(db_session, concert.id)

    assert occupancy.tickets_sold == 30
    assert occupancy.percentage_sold == 15.0
