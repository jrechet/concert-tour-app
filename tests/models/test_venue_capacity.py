"""Tests for the `Venue.capacity` nullable field and its model-level
validation: `None` (unknown) and `0` are valid, negative values are rejected.
"""

import pytest

from src.models import Venue


def test_capacity_none_is_accepted(db_session):
    venue = Venue(name="Unknown Capacity Venue", city="Nowhere", country="Nowhereland", capacity=None)
    db_session.add(venue)
    db_session.commit()
    db_session.refresh(venue)

    assert venue.capacity is None


def test_capacity_zero_is_accepted(db_session):
    venue = Venue(name="Zero Capacity Venue", city="Nowhere", country="Nowhereland", capacity=0)
    db_session.add(venue)
    db_session.commit()
    db_session.refresh(venue)

    assert venue.capacity == 0


def test_negative_capacity_is_rejected(db_session):
    with pytest.raises(ValueError):
        Venue(name="Negative Capacity Venue", city="Nowhere", country="Nowhereland", capacity=-1)
