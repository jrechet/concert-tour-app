"""
Tests for the OccupancyResponse schema.
"""

import pytest
from pydantic import ValidationError

from src.schemas import OccupancyResponse


def test_valid_payload_serialises_with_all_fields():
    schema = OccupancyResponse(
        concert_id=1,
        tickets_sold=15000,
        capacity=20000,
        percentage_sold=75.0,
    )

    data = schema.dict()

    assert data == {
        "concert_id": 1,
        "tickets_sold": 15000,
        "capacity": 20000,
        "percentage_sold": 75.0,
    }


def test_unknown_capacity_serialises_with_none_percentage_and_capacity():
    schema = OccupancyResponse(
        concert_id=1,
        tickets_sold=15000,
        capacity=None,
        percentage_sold=None,
    )

    data = schema.dict()

    assert data["capacity"] is None
    assert data["percentage_sold"] is None


def test_negative_tickets_sold_raises_validation_error():
    with pytest.raises(ValidationError):
        OccupancyResponse(
            concert_id=1,
            tickets_sold=-1,
            capacity=20000,
            percentage_sold=0.0,
        )
