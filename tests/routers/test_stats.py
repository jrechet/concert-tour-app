"""Tests for `GET /api/v1/stats/countries`."""

from datetime import datetime, timedelta

from src.models import ConcertStatus
from tests.fixtures.dashboard_fixtures import create_concert, create_tour, create_venues


def _seed_tour(db_session):
    return create_tour(
        db_session,
        name="Stats Router Tour",
        artist="Test Artist",
        start_date=(datetime.now() - timedelta(days=1)).date(),
        end_date=(datetime.now() + timedelta(days=90)).date(),
        status="active",
    )


def _cancel(db_session, concert):
    concert.status = ConcertStatus.cancelled
    db_session.commit()


def test_get_countries_returns_empty_list_when_no_concerts(client, db_session):
    response = client.get("/api/v1/stats/countries")

    assert response.status_code == 200
    assert response.json() == []


def test_get_countries_returns_counts_ordered_descending(client, db_session):
    tour = _seed_tour(db_session)
    venues = create_venues(db_session, count=3)  # USA, UK, France
    base_time = datetime.now()
    for i in range(3):
        create_concert(db_session, tour, venues[0], day_offset=i, ticket_price="80.00", base_time=base_time)
    for i in range(2):
        create_concert(db_session, tour, venues[1], day_offset=10 + i, ticket_price="80.00", base_time=base_time)
    create_concert(db_session, tour, venues[2], day_offset=20, ticket_price="80.00", base_time=base_time)

    response = client.get("/api/v1/stats/countries")

    assert response.status_code == 200
    assert response.json() == [
        {"country": venues[0].country, "concert_count": 3},
        {"country": venues[1].country, "concert_count": 2},
        {"country": venues[2].country, "concert_count": 1},
    ]


def test_get_countries_excludes_cancelled_concerts(client, db_session):
    tour = _seed_tour(db_session)
    venues = create_venues(db_session, count=2)  # USA, UK
    base_time = datetime.now()
    create_concert(db_session, tour, venues[0], day_offset=1, ticket_price="80.00", base_time=base_time)
    cancelled = create_concert(db_session, tour, venues[0], day_offset=2, ticket_price="80.00", base_time=base_time)
    _cancel(db_session, cancelled)
    # A country whose only concert is cancelled must be absent entirely.
    only_cancelled = create_concert(db_session, tour, venues[1], day_offset=3, ticket_price="80.00", base_time=base_time)
    _cancel(db_session, only_cancelled)

    response = client.get("/api/v1/stats/countries")

    assert response.status_code == 200
    assert response.json() == [{"country": venues[0].country, "concert_count": 1}]


def test_get_countries_response_fields_match_schema(client, db_session):
    tour = _seed_tour(db_session)
    venues = create_venues(db_session, count=1)
    create_concert(db_session, tour, venues[0], day_offset=1, ticket_price="80.00", base_time=datetime.now())

    response = client.get("/api/v1/stats/countries")

    assert response.status_code == 200
    body = response.json()
    assert len(body) == 1
    entry = body[0]
    assert set(entry.keys()) == {"country", "concert_count"}
    assert isinstance(entry["country"], str)
    assert isinstance(entry["concert_count"], int)


def test_unknown_sibling_path_returns_404(client, db_session):
    response = client.get("/api/v1/stats/country")

    assert response.status_code == 404


def test_countries_route_present_in_openapi_schema(client):
    schema = client.get("/openapi.json").json()

    countries_get = schema["paths"]["/api/v1/stats/countries"]["get"]

    assert "stats" in countries_get["tags"]
    response_schema = countries_get["responses"]["200"]["content"]["application/json"]["schema"]
    assert response_schema["items"]["$ref"] == "#/components/schemas/CountryConcertCount"
