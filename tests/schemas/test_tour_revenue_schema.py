"""
Tests for the TourRevenueReport schema.
"""

from decimal import Decimal

import pytest
from pydantic import ValidationError

from src.schemas import TourRevenueReport


def test_valid_payload_round_trips():
    schema = TourRevenueReport(tour_id=1, total_revenue=Decimal("13000.00"), concerts_counted=2)

    data = schema.dict()

    assert data == {
        "tour_id": 1,
        "total_revenue": Decimal("13000.00"),
        "concerts_counted": 2,
    }


def test_negative_total_revenue_raises_validation_error():
    with pytest.raises(ValidationError):
        TourRevenueReport(tour_id=1, total_revenue=Decimal("-1"), concerts_counted=2)


def test_negative_concerts_counted_raises_validation_error():
    with pytest.raises(ValidationError):
        TourRevenueReport(tour_id=1, total_revenue=Decimal("100"), concerts_counted=-1)


def test_zero_values_are_accepted():
    schema = TourRevenueReport(tour_id=1, total_revenue=Decimal("0"), concerts_counted=0)

    assert schema.total_revenue == Decimal("0.00")
    assert schema.concerts_counted == 0


def test_decimal_precision_is_preserved_on_serialization():
    schema = TourRevenueReport(tour_id=1, total_revenue=Decimal("13000"), concerts_counted=2)

    assert schema.model_dump_json() == (
        '{"tour_id":1,"total_revenue":"13000.00","concerts_counted":2}'
    )
