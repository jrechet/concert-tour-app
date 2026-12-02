"""Tests for `GET /api/v1/concerts/export.csv`.

Concerts are seeded through real `Venue`/`Tour` foreign keys (via the
`tests/fixtures/dashboard_fixtures.py` helpers) rather than hardcoded ids.
"""

from datetime import datetime

from tests.fixtures.dashboard_fixtures import create_concert, create_tour, create_venues

BASE_TIME = datetime(2024, 6, 15, 20, 0, 0)


class TestExportConcertsCsv:
    """Coverage for `GET /api/v1/concerts/export.csv`."""

    def test_export_csv_returns_200_and_text_csv_content_type(self, client):
        response = client.get("/api/v1/concerts/export.csv")

        assert response.status_code == 200
        assert response.headers["content-type"].startswith("text/csv")

    def test_export_csv_includes_header_row(self, client):
        response = client.get("/api/v1/concerts/export.csv")

        first_line = response.text.splitlines()[0]
        assert first_line == "date,city,venue,tour"

    def test_export_csv_lists_every_concert_with_city_venue_and_tour(self, client, db_session):
        venues = create_venues(db_session, count=2)
        tour = create_tour(
            db_session, "Neon Skyline World Tour", "Aurora Belle",
            BASE_TIME.date(), BASE_TIME.date(), "active",
        )
        first = create_concert(db_session, tour, venues[0], day_offset=0, ticket_price="80.00", base_time=BASE_TIME)
        second = create_concert(db_session, tour, venues[1], day_offset=5, ticket_price="90.00", base_time=BASE_TIME)

        response = client.get("/api/v1/concerts/export.csv")

        lines = response.text.splitlines()
        assert lines[0] == "date,city,venue,tour"
        assert f"{first.date_time.date().isoformat()},{venues[0].city},{venues[0].name},{tour.name}" in lines
        assert f"{second.date_time.date().isoformat()},{venues[1].city},{venues[1].name},{tour.name}" in lines
        assert len(lines) == 3

    def test_export_csv_returns_200_header_only_when_no_concerts(self, client):
        response = client.get("/api/v1/concerts/export.csv")

        assert response.status_code == 200
        assert response.text.splitlines() == ["date,city,venue,tour"]

    def test_export_csv_sets_attachment_content_disposition(self, client):
        response = client.get("/api/v1/concerts/export.csv")

        assert response.headers["content-disposition"] == 'attachment; filename="concerts.csv"'

    def test_export_csv_rejects_post_with_405(self, client):
        response = client.post("/api/v1/concerts/export.csv")

        assert response.status_code == 405
