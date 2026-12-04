"""Tests for the `Venue.country` field and its model-level validation:
empty or whitespace-only values are rejected, matching `validate_name`.
"""

import pytest

from src.models import Venue


def test_valid_country_is_accepted(db_session):
    venue = Venue(name="Red Rocks Amphitheatre", city="Morrison", country="USA", capacity=9525)
    db_session.add(venue)
    db_session.commit()
    db_session.refresh(venue)

    assert venue.country == "USA"


def test_empty_country_is_rejected(db_session):
    with pytest.raises(ValueError):
        Venue(name="Empty Country Venue", city="Nowhere", country="", capacity=100)


def test_whitespace_only_country_is_rejected(db_session):
    with pytest.raises(ValueError):
        Venue(name="Whitespace Country Venue", city="Nowhere", country="   ", capacity=100)


def test_country_persists_and_is_readable_after_round_trip(db_session):
    venue = Venue(name="Wembley Stadium", city="London", country="United Kingdom", capacity=90000)
    db_session.add(venue)
    db_session.commit()
    db_session.refresh(venue)

    persisted = db_session.query(Venue).filter(Venue.id == venue.id).first()
    assert persisted.country == "United Kingdom"
