"""
Pydantic schemas for Tour entities.
"""

from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from typing import List, Optional
from pydantic import BaseModel, ConfigDict, Field, field_validator, validator

from ..models.tour import TOUR_NAME_MAX_LENGTH, TourStatus

TOUR_CANCEL_REASON_MAX_LENGTH = 500
OCCUPANCY_PERCENTAGE_PRECISION = 2
TOUR_REVENUE_DECIMAL_PLACES = 2


class TourListQuery(BaseModel):
    """Query parameters accepted by `GET /api/v1/tours`.

    Validating `status` here, rather than passing the raw query string
    straight through to the `Tour.status` filter, rejects an
    out-of-vocabulary value before it ever reaches the data layer.
    """

    status: Optional[TourStatus] = Field(None, description="Filter tours by status")


class TourCreate(BaseModel):
    """Schema for creating a new tour."""
    
    name: str = Field(..., min_length=1, max_length=200, description="Tour name")
    artist: str = Field(..., min_length=1, max_length=100, description="Artist name")
    start_date: date = Field(..., description="Tour start date")
    end_date: date = Field(..., description="Tour end date")
    description: Optional[str] = Field(None, max_length=1000, description="Tour description")
    status: Optional[str] = Field("planned", max_length=50, description="Tour status")

    @validator('end_date')
    def validate_end_date(cls, v, values):
        """Ensure end_date is not before start_date."""
        if 'start_date' in values and v < values['start_date']:
            raise ValueError('end_date must be after or equal to start_date')
        return v
    
    class Config:
        """Pydantic configuration."""
        schema_extra = {
            "example": {
                "name": "World Tour 2024",
                "artist": "The Beatles",
                "start_date": "2024-06-01",
                "end_date": "2024-12-31",
                "description": "An amazing world tour featuring classic hits"
            }
        }


class TourUpdate(BaseModel):
    """Schema for updating an existing tour."""
    
    name: Optional[str] = Field(None, min_length=1, max_length=200, description="Tour name")
    artist: Optional[str] = Field(None, min_length=1, max_length=100, description="Artist name")
    start_date: Optional[date] = Field(None, description="Tour start date")
    end_date: Optional[date] = Field(None, description="Tour end date")
    description: Optional[str] = Field(None, max_length=1000, description="Tour description")
    status: Optional[str] = Field(None, max_length=50, description="Tour status")

    @validator('end_date')
    def validate_end_date(cls, v, values):
        """Ensure end_date is not before start_date if both are provided."""
        if v is not None and 'start_date' in values and values['start_date'] is not None:
            if v < values['start_date']:
                raise ValueError('end_date must be after or equal to start_date')
        return v
    
    class Config:
        """Pydantic configuration."""
        schema_extra = {
            "example": {
                "name": "Updated World Tour 2024",
                "description": "Updated description for the tour"
            }
        }


class TourRename(BaseModel):
    """Schema for the request body of a tour rename.

    Named `TourRename` rather than `TourUpdate`: that name is already taken
    by the general partial-update schema above (optional `artist`,
    `start_date`, etc.), used by `PUT /api/v1/tours/{id}`. `name` here is
    required and stripped of surrounding whitespace, mirroring
    `ArtistUpdate`'s blank-rejection but without making the field optional,
    since a rename request with no name doesn't make sense.
    """

    name: str = Field(..., min_length=1, max_length=TOUR_NAME_MAX_LENGTH, description="New tour name")

    @validator('name')
    def validate_name_not_blank(cls, v):
        """Strip surrounding whitespace and reject a blank/whitespace-only value."""
        trimmed = v.strip()
        if not trimmed:
            raise ValueError('name must not be empty or whitespace')
        return trimmed

    class Config:
        """Pydantic configuration."""
        schema_extra = {
            "example": {
                "name": "Summer Tour"
            }
        }


class TourResponse(BaseModel):
    """Schema for tour API responses."""
    
    id: int = Field(..., description="Unique tour identifier")
    name: str = Field(..., description="Tour name")
    artist: str = Field(..., description="Artist name")
    start_date: date = Field(..., description="Tour start date")
    end_date: date = Field(..., description="Tour end date")
    description: Optional[str] = Field(None, description="Tour description")
    status: Optional[str] = Field(None, description="Tour status")

    class Config:
        """Pydantic configuration."""
        orm_mode = True
        schema_extra = {
            "example": {
                "id": 1,
                "name": "World Tour 2024",
                "artist": "The Beatles",
                "start_date": "2024-06-01",
                "end_date": "2024-12-31",
                "description": "An amazing world tour featuring classic hits"
            }
        }


class TourSearchQuery(BaseModel):
    """Query parameters accepted by `GET /api/v1/tours/search`."""

    artist: str = Field(..., min_length=1, description="Artist name to search tours by")

    @validator('artist')
    def validate_artist_not_blank(cls, v):
        """Reject an artist value that is only whitespace, and trim
        surrounding whitespace from valid ones."""
        trimmed = v.strip()
        if not trimmed:
            raise ValueError('artist must not be blank')
        return trimmed

    class Config:
        """Pydantic configuration."""
        schema_extra = {
            "example": {
                "artist": "queen"
            }
        }


# Reuse the existing tour read schema as the item type for search results,
# rather than duplicating its shape.
TourRead = TourResponse


class SoldOutTourRead(BaseModel):
    """Schema for a single entry in `GET /api/v1/tours/sold-out`.

    `TourResponse`/`TourRead` use the pydantic v1 `orm_mode` config key,
    which pydantic v2 does not translate into `from_attributes`, so they
    cannot read ORM attributes without passing `from_attributes=True` at
    every call site. This schema is a thin, properly-configured
    alternative exposing just the fields the listing needs.
    """

    model_config = ConfigDict(from_attributes=True)

    id: int = Field(..., description="Unique tour identifier")
    name: str = Field(..., description="Tour name")
    start_date: date = Field(..., description="Tour start date")
    end_date: date = Field(..., description="Tour end date")
    status: Optional[str] = Field(None, description="Tour status")


class TourSummaryRead(BaseModel):
    """Schema for a single entry in the cancelled-tours listing, exposing
    just the tour's name and its number of concerts."""

    model_config = ConfigDict(from_attributes=True)

    id: int = Field(..., description="Unique tour identifier")
    name: str = Field(..., description="Tour name")
    start_date: date = Field(..., description="Tour start date")
    concert_count: int = Field(..., ge=0, description="Number of concerts on this tour")


class TourSummary(BaseModel):
    """Schema for the tour summary API response."""

    tour_id: int = Field(..., description="Unique tour identifier")
    date_count: int = Field(..., description="Number of tour dates")
    first_date: Optional[date] = Field(None, description="Earliest tour date")
    last_date: Optional[date] = Field(None, description="Latest tour date")
    distinct_city_count: int = Field(..., description="Number of distinct cities visited")

    class Config:
        """Pydantic configuration."""
        orm_mode = True
        schema_extra = {
            "example": {
                "tour_id": 1,
                "date_count": 12,
                "first_date": "2024-06-01",
                "last_date": "2024-12-31",
                "distinct_city_count": 9
            }
        }


class TourCityOut(BaseModel):
    """A single city visited by a tour, with its earliest non-cancelled
    concert date so API consumers can verify the ordering of `cities` in
    `TourCitiesResponse` themselves."""

    model_config = ConfigDict(from_attributes=True)

    city: str = Field(..., description="City name")
    first_concert_date: date = Field(
        ..., description="Date of the tour's earliest non-cancelled concert in this city"
    )


class TourCitiesResponse(BaseModel):
    """Schema for the tour cities API response."""

    model_config = ConfigDict(from_attributes=True)

    tour_id: int = Field(..., description="Unique tour identifier")
    cities: List[TourCityOut] = Field(..., description="Distinct cities visited, in date order")


class CancelTourRequest(BaseModel):
    """Schema for requesting cancellation of a tour."""

    reason: str = Field(..., min_length=1, description="Reason for cancelling the tour")

    @validator('reason')
    def validate_reason_not_blank(cls, v):
        """Reject a reason that is only whitespace, and trim surrounding
        whitespace from valid ones."""
        trimmed = v.strip()
        if not trimmed:
            raise ValueError('reason must not be blank')
        return trimmed

    class Config:
        """Pydantic configuration."""
        schema_extra = {
            "example": {
                "reason": "Artist illness"
            }
        }


class CancelTourResponse(BaseModel):
    """Schema for the tour cancellation API response."""

    cancelled_count: int = Field(..., description="Number of concerts cancelled")

    class Config:
        """Pydantic configuration."""
        schema_extra = {
            "example": {
                "cancelled_count": 5
            }
        }


class TourCancelRequest(BaseModel):
    """Schema for requesting cancellation of a tour."""

    reason: str = Field(
        ...,
        min_length=1,
        max_length=TOUR_CANCEL_REASON_MAX_LENGTH,
        description="Reason for cancelling the tour",
    )

    @validator('reason')
    def validate_reason_not_blank(cls, v):
        """Reject a reason that is only whitespace, and trim surrounding
        whitespace from valid ones."""
        trimmed = v.strip()
        if not trimmed:
            raise ValueError('reason must not be blank')
        return trimmed

    class Config:
        """Pydantic configuration."""
        schema_extra = {
            "example": {
                "reason": "Artist illness"
            }
        }


class TourCancelResponse(BaseModel):
    """Schema for the tour cancellation API response."""

    tour_id: int = Field(..., description="Unique tour identifier")
    cancelled_count: int = Field(..., description="Number of concerts actually cancelled")

    class Config:
        """Pydantic configuration."""
        schema_extra = {
            "example": {
                "tour_id": 1,
                "cancelled_count": 5
            }
        }


class TourSpanResponse(BaseModel):
    """Schema for the tour span API response."""

    first_date: Optional[date] = Field(None, description="Earliest non-cancelled concert date")
    last_date: Optional[date] = Field(None, description="Latest non-cancelled concert date")
    days_between: Optional[int] = Field(None, description="Number of calendar days between first_date and last_date")

    class Config:
        """Pydantic configuration."""
        orm_mode = True
        schema_extra = {
            "example": {
                "first_date": "2024-06-01",
                "last_date": "2024-12-31",
                "days_between": 213
            }
        }


class TourSpanRead(BaseModel):
    """Schema for the tour span API response, with all fields nullable so
    an empty tour (no concerts) can be represented."""

    model_config = ConfigDict(from_attributes=True)

    first_concert_date: Optional[date] = Field(None, description="Earliest non-cancelled concert date")
    last_concert_date: Optional[date] = Field(None, description="Latest non-cancelled concert date")
    duration_days: Optional[int] = Field(None, description="Number of calendar days between first_concert_date and last_concert_date")


class TourOccupancyResponse(BaseModel):
    """Schema for the tour occupancy API response."""

    tickets_sold: int = Field(..., description="Tickets sold across the tour's non-cancelled concerts")
    total_capacity: int = Field(..., description="Total venue capacity across the tour's non-cancelled concerts")
    percentage_sold: float = Field(..., description="Tickets sold as a percentage of total capacity, rounded to 2 decimal places")

    class Config:
        """Pydantic configuration."""
        orm_mode = True
        schema_extra = {
            "example": {
                "tickets_sold": 24000,
                "total_capacity": 30000,
                "percentage_sold": 80.0,
            }
        }


class TourOccupancySchema(BaseModel):
    """Schema for the tour occupancy API response."""

    tour_id: int = Field(..., description="Unique tour identifier")
    tickets_sold: int = Field(..., description="Tickets sold across the tour's non-cancelled concerts")
    total_capacity: int = Field(..., description="Total venue capacity across the tour's non-cancelled concerts")
    percentage_sold: float = Field(
        ...,
        description=f"Tickets sold as a percentage of total capacity, rounded to {OCCUPANCY_PERCENTAGE_PRECISION} decimal places",
    )

    class Config:
        """Pydantic configuration."""
        orm_mode = True
        schema_extra = {
            "example": {
                "tour_id": 1,
                "tickets_sold": 24000,
                "total_capacity": 30000,
                "percentage_sold": 80.0,
            }
        }


class TourRevenue(BaseModel):
    """Schema for the tour revenue API response."""

    revenue: Decimal = Field(..., description="Total ticket revenue for the tour")
    concert_count: int = Field(..., description="Number of concerts the revenue was summed over")

    class Config:
        """Pydantic configuration."""
        orm_mode = True
        schema_extra = {
            "example": {
                "revenue": "13000.00",
                "concert_count": 2
            }
        }


class TourRevenueReport(BaseModel):
    """Schema for the tour revenue report API response."""

    tour_id: int = Field(..., description="Unique tour identifier")
    total_revenue: Decimal = Field(
        ..., ge=0, description="Total ticket revenue summed across the tour's counted concerts"
    )
    concerts_counted: int = Field(..., ge=0, description="Number of concerts the revenue was summed over")

    @field_validator("total_revenue")
    @classmethod
    def quantize_total_revenue(cls, v: Decimal) -> Decimal:
        """Round to `TOUR_REVENUE_DECIMAL_PLACES` decimal places so the
        serialized value always carries the same precision as money,
        regardless of how many decimals the summed input had."""
        return v.quantize(Decimal(10) ** -TOUR_REVENUE_DECIMAL_PLACES, rounding=ROUND_HALF_UP)

    class Config:
        """Pydantic configuration."""
        schema_extra = {
            "example": {
                "tour_id": 1,
                "total_revenue": "13000.00",
                "concerts_counted": 2
            }
        }
