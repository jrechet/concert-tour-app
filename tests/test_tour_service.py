"""Unit tests for `get_tour_revenue`, independent of the HTTP layer."""

from datetime import datetime, timedelta
from decimal import Decimal

import pytest

from src.models import Concert, Tour
from src.schemas.tour import TourStatus
from src.services.tour_service import (
    TourNotFoundError,
    duplicate_tour,
    get_tour_cities,
    get_tour_revenue,
    get_tour_span,
    list_tours,
)
from tests.fixtures.dashboard_fixtures import create_concert, create_tour, create_venues

BASE_TIME = datetime(2024, 6, 15, 20, 0, 0)


class TestGetTourRevenue:
    """Coverage for `get_tour_revenue`."""

    def test_mixed_cancelled_and_active_concerts_excludes_cancelled(self, db_session):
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
        create_concert(
            db_session, tour, venues[0], day_offset=2, ticket_price="999.00",
            base_time=BASE_TIME, tickets_sold=200,
            is_cancelled=True, cancellation_reason="Artist illness",
        )

        result = get_tour_revenue(db_session, tour.id)

        assert result.revenue == Decimal("80.00") * 100 + Decimal("120.00") * 50
        assert result.concert_count == 2

    def test_tour_with_zero_concerts_returns_zero_revenue_and_count(self, db_session):
        tour = create_tour(
            db_session, "Unannounced Tour", "TBD Collective",
            BASE_TIME.date(), BASE_TIME.date(), "planned",
        )

        result = get_tour_revenue(db_session, tour.id)

        assert result.revenue == Decimal("0")
        assert result.concert_count == 0

    def test_unknown_tour_id_returns_none(self, db_session):
        assert get_tour_revenue(db_session, 999999) is None


class TestGetTourCities:
    """Coverage for `get_tour_cities`."""

    def test_excludes_cancelled_and_dedupes_preserving_date_order(self, db_session):
        venues = create_venues(db_session, count=3)
        tour = create_tour(
            db_session, "Neon Skyline World Tour", "Aurora Belle",
            BASE_TIME.date(), BASE_TIME.date(), "active",
        )
        # Inserted out of date order, to prove ordering comes from date_time,
        # not insertion order.
        create_concert(db_session, tour, venues[1], day_offset=1, ticket_price="80.00", base_time=BASE_TIME)
        create_concert(db_session, tour, venues[0], day_offset=0, ticket_price="80.00", base_time=BASE_TIME)
        # A repeat visit to venues[0]'s city later in the tour shouldn't
        # produce a duplicate entry.
        create_concert(db_session, tour, venues[0], day_offset=3, ticket_price="80.00", base_time=BASE_TIME)
        # A cancelled concert's city should be excluded entirely.
        create_concert(
            db_session, tour, venues[2], day_offset=2, ticket_price="80.00", base_time=BASE_TIME,
            is_cancelled=True, cancellation_reason="Artist illness",
        )

        result = get_tour_cities(db_session, tour.id)

        assert [(c.city, c.first_concert_date) for c in result] == [
            (venues[0].city, BASE_TIME.date()),
            (venues[1].city, BASE_TIME.date() + timedelta(days=1)),
        ]

    def test_tour_with_zero_concerts_returns_empty_list(self, db_session):
        tour = create_tour(
            db_session, "Unannounced Tour", "TBD Collective",
            BASE_TIME.date(), BASE_TIME.date(), "planned",
        )

        assert get_tour_cities(db_session, tour.id) == []

    def test_unknown_tour_id_returns_none(self, db_session):
        assert get_tour_cities(db_session, 999999) is None


class TestGetTourSpan:
    """Coverage for `get_tour_span`."""

    def test_excludes_cancelled_concerts_from_span(self, db_session):
        venues = create_venues(db_session, count=3)
        tour = create_tour(
            db_session, "Neon Skyline World Tour", "Aurora Belle",
            BASE_TIME.date(), BASE_TIME.date(), "active",
        )
        create_concert(db_session, tour, venues[0], day_offset=1, ticket_price="80.00", base_time=BASE_TIME)
        create_concert(db_session, tour, venues[1], day_offset=3, ticket_price="80.00", base_time=BASE_TIME)
        # Latest concert by date is cancelled, so it shouldn't set last_date.
        create_concert(
            db_session, tour, venues[2], day_offset=10, ticket_price="80.00", base_time=BASE_TIME,
            is_cancelled=True, cancellation_reason="Artist illness",
        )

        result = get_tour_span(tour.id, db_session)

        assert result.first_date == (BASE_TIME + timedelta(days=1)).date()
        assert result.last_date == (BASE_TIME + timedelta(days=3)).date()
        assert result.days_between == 2

    def test_single_concert_has_zero_days_between(self, db_session):
        venues = create_venues(db_session, count=1)
        tour = create_tour(
            db_session, "Solo Night Tour", "Aurora Belle",
            BASE_TIME.date(), BASE_TIME.date(), "active",
        )
        create_concert(db_session, tour, venues[0], day_offset=0, ticket_price="80.00", base_time=BASE_TIME)

        result = get_tour_span(tour.id, db_session)

        assert result.first_date == result.last_date == BASE_TIME.date()
        assert result.days_between == 0

    def test_tour_with_zero_non_cancelled_concerts_returns_all_none(self, db_session):
        venues = create_venues(db_session, count=1)
        tour = create_tour(
            db_session, "Cancelled Tour", "Aurora Belle",
            BASE_TIME.date(), BASE_TIME.date(), "cancelled",
        )
        create_concert(
            db_session, tour, venues[0], day_offset=0, ticket_price="80.00", base_time=BASE_TIME,
            is_cancelled=True, cancellation_reason="Artist illness",
        )

        result = get_tour_span(tour.id, db_session)

        assert result == (None, None, None)

    def test_tour_with_no_concerts_returns_all_none(self, db_session):
        tour = create_tour(
            db_session, "Unannounced Tour", "TBD Collective",
            BASE_TIME.date(), BASE_TIME.date(), "planned",
        )

        result = get_tour_span(tour.id, db_session)

        assert result == (None, None, None)

    def test_unknown_tour_id_raises_tour_not_found_error(self, db_session):
        with pytest.raises(TourNotFoundError):
            get_tour_span(999999, db_session)


class TestDuplicateTour:
    """Coverage for `duplicate_tour`."""

    def test_duplicates_tour_with_same_artist_planned_status_and_no_concerts(self, db_session):
        venues = create_venues(db_session, count=1)
        source = create_tour(
            db_session, "Neon Skyline World Tour", "Aurora Belle",
            BASE_TIME.date(), BASE_TIME.date(), "active",
        )
        create_concert(db_session, source, venues[0], day_offset=0, ticket_price="80.00", base_time=BASE_TIME)

        result = duplicate_tour(db_session, source.id)

        assert result is not None
        assert result.id != source.id
        assert result.name == "Neon Skyline World Tour (copy)"
        assert result.artist == source.artist
        assert result.status == "planned"

        persisted = db_session.query(Tour).filter(Tour.id == result.id).first()
        assert persisted is not None
        assert persisted.name == "Neon Skyline World Tour (copy)"

        concert_count = (
            db_session.query(Concert).filter(Concert.tour_id == result.id).count()
        )
        assert concert_count == 0

    def test_unknown_tour_id_returns_none_and_writes_nothing(self, db_session):
        result = duplicate_tour(db_session, 999999)

        assert result is None
        assert db_session.query(Tour).count() == 0


class TestListTours:
    """Coverage for `list_tours`."""

    @pytest.fixture
    def seeded_tours(self, db_session):
        """One tour per `TourStatus` member, plus two extra `planned` tours."""
        planned = [
            create_tour(
                db_session, "Unannounced Tour", "TBD Collective",
                BASE_TIME.date(), BASE_TIME.date(), TourStatus.PLANNED.value,
            ),
            create_tour(
                db_session, "Homecoming Revival Tour", "The Midnight Collective",
                BASE_TIME.date(), BASE_TIME.date(), TourStatus.PLANNED.value,
            ),
            create_tour(
                db_session, "Opening Night Tour", "Nova Reyes",
                BASE_TIME.date(), BASE_TIME.date(), TourStatus.PLANNED.value,
            ),
        ]
        active = create_tour(
            db_session, "Neon Skyline World Tour", "Aurora Belle",
            BASE_TIME.date(), BASE_TIME.date(), TourStatus.ACTIVE.value,
        )
        completed = create_tour(
            db_session, "River Stone Farewell Tour", "River Stone",
            BASE_TIME.date(), BASE_TIME.date(), TourStatus.COMPLETED.value,
        )
        return {"planned": planned, "active": active, "completed": completed}

    def test_filters_by_active_status(self, db_session, seeded_tours):
        result = list_tours(db_session, status=TourStatus.ACTIVE)

        assert [t.id for t in result] == [seeded_tours["active"].id]

    def test_filters_by_completed_status(self, db_session, seeded_tours):
        result = list_tours(db_session, status=TourStatus.COMPLETED)

        assert [t.id for t in result] == [seeded_tours["completed"].id]

    def test_filters_by_planned_status_returns_all_matching(self, db_session, seeded_tours):
        result = list_tours(db_session, status=TourStatus.PLANNED)

        assert {t.id for t in result} == {t.id for t in seeded_tours["planned"]}

    def test_status_with_no_matching_rows_returns_empty_list(self, db_session, seeded_tours):
        extra_completed = db_session.query(Tour).filter(
            Tour.status == TourStatus.COMPLETED.value
        ).all()
        for tour in extra_completed:
            db_session.delete(tour)
        db_session.commit()

        result = list_tours(db_session, status=TourStatus.COMPLETED)

        assert result == []

    def test_no_status_returns_every_seeded_tour(self, db_session, seeded_tours):
        result = list_tours(db_session, status=None)

        expected_ids = {
            *(t.id for t in seeded_tours["planned"]),
            seeded_tours["active"].id,
            seeded_tours["completed"].id,
        }
        assert {t.id for t in result} == expected_ids
        assert len(result) == len(expected_ids)
