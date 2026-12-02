"""Unit tests for `rows_to_csv`, independent of the database."""

import csv
import io
from datetime import date
from types import SimpleNamespace

from src.services.concert_csv_export import CONCERT_EXPORT_HEADER, rows_to_csv


def _row(row_date=None, city=None, venue=None, tour=None):
    return SimpleNamespace(date=row_date, city=city, venue=venue, tour=tour)


def test_header_row_is_always_first():
    result = rows_to_csv([_row(date(2026, 1, 1), "Paris", "Zenith", "World Tour")])

    assert result.startswith("date,city,venue,tour\r\n")


def test_one_line_per_row_in_header_order():
    rows = [
        _row(date(2026, 1, 1), "Paris", "Zenith", "World Tour"),
        _row(date(2026, 2, 1), "Berlin", "Arena", "World Tour"),
    ]

    result = rows_to_csv(rows)
    lines = result.split("\r\n")

    assert lines[0] == "date,city,venue,tour"
    assert lines[1] == "2026-01-01,Paris,Zenith,World Tour"
    assert lines[2] == "2026-02-01,Berlin,Arena,World Tour"
    assert lines[3] == ""


def test_date_is_rendered_iso():
    result = rows_to_csv([_row(date(2026, 3, 9), "City", "Venue", "Tour")])

    data_line = result.split("\r\n")[1]

    assert data_line.startswith("2026-03-09,")


def test_fields_with_commas_quotes_and_newlines_round_trip():
    tricky_city = 'City, with "comma and quote"'
    tricky_venue = "Venue\nwith newline"
    rows = [_row(date(2026, 4, 1), tricky_city, tricky_venue, "Tour")]

    result = rows_to_csv(rows)
    reader = csv.reader(io.StringIO(result))

    assert next(reader) == list(CONCERT_EXPORT_HEADER)
    assert next(reader) == ["2026-04-01", tricky_city, tricky_venue, "Tour"]


def test_none_values_become_empty_fields():
    result = rows_to_csv([_row()])

    data_line = result.split("\r\n")[1]

    assert data_line == ",,,"


def test_empty_input_returns_header_only():
    result = rows_to_csv([])

    assert result == "date,city,venue,tour\r\n"
