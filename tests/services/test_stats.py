"""Unit tests for `count_concerts_by_country`."""

from datetime import datetime

from src.schemas.stats import CountryConcertCount
from src.services.concert_service import cancel_concert
from src.services.stats import count_concerts_by_country
from tests.fixtures.dashboard_fixtures import create_concert, create_tour, create_venues

BASE_TIME = datetime(2024, 6, 17, 20, 0, 0)


def _make_tour(db_session, name="Neon Skyline World Tour", artist="Aurora Belle"):
    return create_tour(db_session, name, artist, BASE_TIME.date(), BASE_TIME.date(), "active")


class TestCountConcertsByCountry:
    """Coverage for `count_concerts_by_country`."""

    def test_empty_database_returns_empty_list(self, db_session):
        assert count_concerts_by_country(db_session) == []

    def test_single_country_with_three_concerts(self, db_session):
        venues = create_venues(db_session, count=1)  # Madison Square Garden, USA
        tour = _make_tour(db_session)
        for i in range(3):
            create_concert(
                db_session, tour, venues[0], day_offset=i, ticket_price="80.00",
                base_time=BASE_TIME,
            )

        result = count_concerts_by_country(db_session)

        assert len(result) == 1
        assert result[0].country == venues[0].country
        assert result[0].concert_count == 3

    def test_three_countries_ordered_by_count_descending(self, db_session):
        venues = create_venues(db_session, count=3)  # USA, UK, France
        tour = _make_tour(db_session)
        for i in range(3):
            create_concert(
                db_session, tour, venues[0], day_offset=i, ticket_price="80.00",
                base_time=BASE_TIME,
            )
        for i in range(2):
            create_concert(
                db_session, tour, venues[1], day_offset=10 + i, ticket_price="80.00",
                base_time=BASE_TIME,
            )
        create_concert(
            db_session, tour, venues[2], day_offset=20, ticket_price="80.00",
            base_time=BASE_TIME,
        )

        result = count_concerts_by_country(db_session)

        assert [entry.country for entry in result] == [venues[0].country, venues[1].country, venues[2].country]
        assert [entry.concert_count for entry in result] == [3, 2, 1]

    def test_ties_broken_by_country_ascending(self, db_session):
        venues = create_venues(db_session, count=2)  # USA, UK
        tour = _make_tour(db_session)
        create_concert(
            db_session, tour, venues[0], day_offset=0, ticket_price="80.00",
            base_time=BASE_TIME,
        )
        create_concert(
            db_session, tour, venues[1], day_offset=1, ticket_price="90.00",
            base_time=BASE_TIME,
        )

        result = count_concerts_by_country(db_session)

        assert [entry.country for entry in result] == ["UK", "USA"]
        assert [entry.concert_count for entry in result] == [1, 1]

    def test_cancelled_concerts_not_counted(self, db_session):
        venues = create_venues(db_session, count=1)
        tour = _make_tour(db_session)
        scheduled = create_concert(
            db_session, tour, venues[0], day_offset=0, ticket_price="80.00",
            base_time=BASE_TIME,
        )
        cancelled = create_concert(
            db_session, tour, venues[0], day_offset=1, ticket_price="80.00",
            base_time=BASE_TIME,
        )
        cancel_concert(db_session, cancelled.id)

        result = count_concerts_by_country(db_session)

        assert len(result) == 1
        assert result[0].country == venues[0].country
        assert result[0].concert_count == 1
        assert scheduled.id != cancelled.id

    def test_country_with_only_cancelled_concerts_is_absent(self, db_session):
        venues = create_venues(db_session, count=1)
        tour = _make_tour(db_session)
        concert = create_concert(
            db_session, tour, venues[0], day_offset=0, ticket_price="80.00",
            base_time=BASE_TIME,
        )
        cancel_concert(db_session, concert.id)

        result = count_concerts_by_country(db_session)

        assert result == []

    def test_concerts_across_two_venues_in_same_country_are_summed(self, db_session):
        venues = create_venues(db_session, count=5)  # includes USA: index 0 and index 4
        usa_venues = [venue for venue in venues if venue.country == "USA"]
        assert len(usa_venues) >= 2
        tour = _make_tour(db_session)
        create_concert(
            db_session, tour, usa_venues[0], day_offset=0, ticket_price="80.00",
            base_time=BASE_TIME,
        )
        create_concert(
            db_session, tour, usa_venues[1], day_offset=1, ticket_price="90.00",
            base_time=BASE_TIME,
        )

        result = count_concerts_by_country(db_session)

        usa_rows = [entry for entry in result if entry.country == "USA"]
        assert len(usa_rows) == 1
        assert usa_rows[0].concert_count == 2

    def test_result_items_are_country_concert_count_instances(self, db_session):
        venues = create_venues(db_session, count=1)
        tour = _make_tour(db_session)
        create_concert(
            db_session, tour, venues[0], day_offset=0, ticket_price="80.00",
            base_time=BASE_TIME,
        )

        result = count_concerts_by_country(db_session)

        assert len(result) == 1
        assert isinstance(result[0], CountryConcertCount)
