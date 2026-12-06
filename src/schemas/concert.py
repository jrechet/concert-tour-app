"""
Pydantic schemas for Concert entities.
"""

import os
from datetime import date, datetime, timedelta, timezone
from typing import Optional
from pydantic import (
    AliasPath,
    BaseModel,
    ConfigDict,
    Field,
    field_serializer,
    field_validator,
    model_validator,
    root_validator,
    validator,
)
from decimal import Decimal

from ..models.concert import ConcertStatus

RESCHEDULE_CLOCK_SKEW_TOLERANCE_SECONDS = float(
    os.getenv("CONCERT_RESCHEDULE_CLOCK_SKEW_TOLERANCE_SECONDS", "0")
)

MAX_NOTES_LENGTH = 500

# Mirrors the `Concert.ticket_price` column (`Numeric(10, 2)`).
TICKET_PRICE_MAX_DIGITS = 10
TICKET_PRICE_DECIMAL_PLACES = 2
MIN_TICKET_PRICE = Decimal("0")

# Local alias so `ConcertOut.date` (a field literally named `date`) can be
# annotated with the `date` type without pydantic mistaking the field for
# its own type annotation.
_ConcertOutDate = date


class ConcertCreate(BaseModel):
    """Schema for creating a new concert."""

    tour_id: int = Field(..., gt=0, description="ID of the tour this concert belongs to")
    venue: str = Field(..., min_length=1, max_length=200, description="Concert venue name")
    city: str = Field(..., min_length=1, max_length=100, description="City where concert takes place")
    country: str = Field(..., min_length=1, max_length=100, description="Country where concert takes place")
    date_time: datetime = Field(..., description="Concert date and time")
    ticket_price: Optional[Decimal] = Field(None, ge=0, decimal_places=2, description="Ticket price")
    capacity: Optional[int] = Field(None, gt=0, description="Venue capacity")

    @validator('date_time')
    def validate_future_date(cls, v):
        """Ensure concert date is in the future."""
        if v <= datetime.now():
            raise ValueError('Concert date must be in the future')
        return v

    class Config:
        """Pydantic configuration."""
        schema_extra = {
            "example": {
                "tour_id": 1,
                "venue": "Madison Square Garden",
                "city": "New York",
                "country": "USA",
                "date_time": "2024-07-15T20:00:00",
                "ticket_price": "150.00",
                "capacity": 20000
            }
        }


class ConcertUpdate(BaseModel):
    """Schema for updating an existing concert."""

    tour_id: Optional[int] = Field(None, gt=0, description="ID of the tour this concert belongs to")
    venue: Optional[str] = Field(None, min_length=1, max_length=200, description="Concert venue name")
    city: Optional[str] = Field(None, min_length=1, max_length=100, description="City where concert takes place")
    country: Optional[str] = Field(None, min_length=1, max_length=100, description="Country where concert takes place")
    date_time: Optional[datetime] = Field(None, description="Concert date and time")
    ticket_price: Optional[Decimal] = Field(None, ge=0, decimal_places=2, description="Ticket price")
    capacity: Optional[int] = Field(None, gt=0, description="Venue capacity")

    @validator('date_time')
    def validate_future_date(cls, v):
        """Ensure concert date is in the future if provided."""
        if v is not None and v <= datetime.now():
            raise ValueError('Concert date must be in the future')
        return v

    class Config:
        """Pydantic configuration."""
        schema_extra = {
            "example": {
                "venue": "Updated Venue Name",
                "ticket_price": "175.00"
            }
        }


class TicketPriceUpdate(BaseModel):
    """Schema for the request body of the update-ticket-price endpoint."""

    ticket_price: Decimal = Field(..., description="New ticket price")

    @validator("ticket_price")
    def validate_ticket_price_not_negative(cls, v):
        """Reject a negative ticket price."""
        if v < 0:
            raise ValueError("ticket_price must not be negative")
        return v

    class Config:
        """Pydantic configuration."""
        schema_extra = {
            "example": {
                "ticket_price": "175.00",
            }
        }


class ConcertPriceUpdate(BaseModel):
    """Schema for the request body of a concert ticket-price update.

    `ticket_price` is accepted as a string (e.g. `"49.50"`) and coerced to
    `Decimal`, matching the precision of the `Concert.ticket_price` column,
    so a negative value is rejected by validation before it reaches the
    route handler.
    """

    ticket_price: Decimal = Field(
        ...,
        ge=MIN_TICKET_PRICE,
        max_digits=TICKET_PRICE_MAX_DIGITS,
        decimal_places=TICKET_PRICE_DECIMAL_PLACES,
        description="New ticket price",
    )

    class Config:
        """Pydantic configuration."""
        schema_extra = {
            "example": {
                "ticket_price": "49.50",
            }
        }


class ConcertRescheduleRequest(BaseModel):
    """Schema for the request body of the reschedule-concert endpoint."""

    date_time: datetime = Field(..., description="New concert date and time")

    class Config:
        """Pydantic configuration."""
        schema_extra = {
            "example": {
                "date_time": "2024-08-01T20:00:00",
            }
        }


class ConcertReschedule(BaseModel):
    """Schema for the request body of `PATCH /api/v1/concerts/{id}`.

    Rejects a `date_time` that is not strictly in the future so FastAPI
    returns a 422 before the route handler is ever reached.
    """

    model_config = ConfigDict(
        extra="forbid",
        json_schema_extra={"example": {"date_time": "2024-08-01T20:00:00+00:00"}},
    )

    date_time: datetime = Field(..., description="New concert date and time")

    @field_validator("date_time")
    @classmethod
    def validate_future_date_time(cls, v: datetime) -> datetime:
        """Normalise naive input to UTC and reject anything not strictly
        in the future, allowing for a configurable clock-skew tolerance."""
        if v.tzinfo is None:
            v = v.replace(tzinfo=timezone.utc)
        else:
            v = v.astimezone(timezone.utc)

        earliest_acceptable = datetime.now(timezone.utc) - timedelta(
            seconds=RESCHEDULE_CLOCK_SKEW_TOLERANCE_SECONDS
        )
        if v <= earliest_acceptable:
            raise ValueError("date_time must be strictly in the future")
        return v


def _now_utc() -> datetime:
    """Single source of truth for "now" when validating `date_time` fields
    below, so tests can monkeypatch this function instead of sleeping."""
    return datetime.now(timezone.utc)


class ConcertDuplicateRequest(BaseModel):
    """Schema for the request body of the duplicate-concert endpoint.

    Rejects a `date_time` strictly before now; "now" itself is accepted.
    """

    model_config = ConfigDict(
        json_schema_extra={"example": {"date_time": "2024-08-01T20:00:00+00:00"}},
    )

    date_time: datetime = Field(..., description="Date and time for the duplicated concert")

    @field_validator("date_time")
    @classmethod
    def validate_not_in_past(cls, v: datetime) -> datetime:
        """Reject a `date_time` in the past, comparing naive input as if
        it were UTC without altering the value returned to the caller."""
        comparable = v if v.tzinfo is not None else v.replace(tzinfo=timezone.utc)
        if comparable < _now_utc():
            raise ValueError("date_time must not be in the past")
        return v


class ConcertNotesUpdate(BaseModel):
    """Schema for the request body of the update-concert-notes endpoint."""

    notes: str = Field(
        ..., max_length=MAX_NOTES_LENGTH, description="Free-text notes about this concert"
    )

    class Config:
        """Pydantic configuration."""
        schema_extra = {
            "example": {
                "notes": "VIP meet-and-greet before doors open",
            }
        }


class ConcertPriceFilter(BaseModel):
    """Query-parameter validation for the `min_price`/`max_price` filters on
    the concerts list endpoint.

    Cross-field validation (rejecting `min_price > max_price`) happens here,
    at the validation layer, so FastAPI reports it as a standard 422
    validation error rather than the business logic having to raise one.
    """

    min_price: Optional[float] = Field(None, ge=0, description="Minimum ticket price to include")
    max_price: Optional[float] = Field(None, ge=0, description="Maximum ticket price to include")

    @root_validator(skip_on_failure=True)
    def validate_price_range(cls, values):
        """Reject a `min_price` above `max_price` when both are given."""
        min_price = values.get("min_price")
        max_price = values.get("max_price")
        if min_price is not None and max_price is not None and min_price > max_price:
            raise ValueError("min_price must not be greater than max_price")
        return values


class ConcertDateRangeQuery(BaseModel):
    """Query-parameter validation for the `start`/`end` date range on
    `GET /api/v1/concerts/between`.

    Cross-field validation (rejecting `start > end`) happens here, at the
    validation layer, so FastAPI reports it as a standard 422 validation
    error and the router stays thin.
    """

    start: date = Field(..., description="Start of the date range (YYYY-MM-DD), inclusive")
    end: date = Field(..., description="End of the date range (YYYY-MM-DD), inclusive")

    @model_validator(mode="after")
    def validate_date_range(self) -> "ConcertDateRangeQuery":
        """Reject a `start` that falls after `end`."""
        if self.start > self.end:
            raise ValueError("start must be on or before end")
        return self


class NextConcertVenue(BaseModel):
    """Nested venue details embedded in `ConcertNextResponse`."""

    name: str = Field(..., description="Venue name")
    capacity: Optional[int] = Field(None, description="Venue capacity")

    class Config:
        """Pydantic configuration."""
        orm_mode = True


class NextConcertCity(BaseModel):
    """Nested city details embedded in `ConcertNextResponse`.

    The `Venue` model stores `city`/`country` as plain string columns
    rather than a separate City entity, so these are sourced from the
    concert's venue rather than a distinct relationship.
    """

    name: str = Field(..., description="City name")
    country: str = Field(..., description="Country name")

    class Config:
        """Pydantic configuration."""
        orm_mode = True


class ConcertNextResponse(BaseModel):
    """Schema for the next upcoming, non-cancelled concert, with its
    venue and city eagerly loaded and nested."""

    id: int = Field(..., description="Unique concert identifier")
    date_time: datetime = Field(..., description="Concert date and time")
    is_cancelled: bool = Field(..., description="Whether this concert has been cancelled")
    venue: NextConcertVenue = Field(..., description="Venue hosting this concert")
    city: NextConcertCity = Field(..., description="City where this concert takes place")

    class Config:
        """Pydantic configuration."""
        orm_mode = True
        schema_extra = {
            "example": {
                "id": 1,
                "date_time": "2024-07-15T20:00:00",
                "is_cancelled": False,
                "venue": {"name": "Madison Square Garden", "capacity": 20000},
                "city": {"name": "New York", "country": "USA"},
            }
        }


class ConcertResponse(BaseModel):
    """Schema for concert API responses.

    Field names mirror the actual `Concert` model (a `venue_id` foreign
    key, not a free-text venue/city/country trio). `remaining_tickets`,
    `sold_out`, and `is_almost_sold_out` are derived read-only properties
    computed from the linked venue's capacity and `tickets_sold` — they are
    never accepted as input on `ConcertCreate`/`ConcertUpdate`.
    """

    id: int = Field(..., description="Unique concert identifier")
    tour_id: int = Field(..., description="ID of the tour this concert belongs to")
    venue_id: int = Field(..., description="ID of the venue hosting this concert")
    venue_name: Optional[str] = Field(None, description="Name of the venue hosting this concert")
    venue_city: Optional[str] = Field(None, description="City of the venue hosting this concert")
    date_time: datetime = Field(..., description="Concert date and time")
    days_until_concert: int = Field(
        ..., description="Calendar days from now until this concert's date; 0 today, negative once it has passed"
    )
    ticket_price: Optional[Decimal] = Field(None, description="Ticket price")
    tickets_sold: int = Field(..., description="Number of tickets sold so far")
    remaining_tickets: Optional[int] = Field(
        None, description="Tickets still available; null when the venue's capacity is unknown"
    )
    tickets_remaining: Optional[int] = Field(
        None,
        description=(
            "Alias for `remaining_tickets`, using the `tickets_`-prefixed naming of "
            "`tickets_sold`; null when the venue's capacity is unknown"
        ),
    )
    sold_out: bool = Field(..., description="Whether every ticket for this concert has been sold")
    is_sold_out: bool = Field(
        ..., description="Alias for `sold_out`, using the `is_`-prefixed naming of the other boolean fields"
    )
    is_almost_sold_out: bool = Field(
        ..., description="Whether fewer than the configured threshold of tickets remain"
    )
    is_cancelled: bool = Field(..., description="Whether this concert has been cancelled")
    cancellation_reason: Optional[str] = Field(
        None, description="Free-text reason for cancellation; null when the concert is not cancelled"
    )
    notes: Optional[str] = Field(
        None, max_length=MAX_NOTES_LENGTH, description="Free-text notes about this concert; null when none have been added"
    )
    status: ConcertStatus = Field(..., description="Concert lifecycle status")

    class Config:
        """Pydantic configuration."""
        orm_mode = True
        schema_extra = {
            "example": {
                "id": 1,
                "tour_id": 1,
                "venue_id": 1,
                "venue_name": "Madison Square Garden",
                "venue_city": "New York",
                "date_time": "2024-07-15T20:00:00",
                "days_until_concert": 30,
                "ticket_price": "150.00",
                "tickets_sold": 15000,
                "remaining_tickets": 5000,
                "tickets_remaining": 5000,
                "sold_out": False,
                "is_sold_out": False,
                "is_almost_sold_out": True,
                "is_cancelled": False,
                "cancellation_reason": None,
                "notes": None,
                "status": "scheduled"
            }
        }


class NextConcertResponse(BaseModel):
    """Schema for the next-concert endpoint's response.

    Deliberately flat (unlike `ConcertNextResponse`'s nested venue/city),
    matching the `tickets_remaining` naming used elsewhere in this module.
    """

    model_config = ConfigDict(from_attributes=True)

    concert_id: int = Field(..., description="Unique concert identifier")
    date: datetime = Field(..., description="Concert's scheduled date and time")
    venue_name: str = Field(..., min_length=1, description="Name of the venue hosting this concert")
    venue_city: str = Field(..., min_length=1, description="City of the venue hosting this concert")
    tickets_remaining: int = Field(..., ge=0, description="Number of tickets still available")


class NextConcertVenueResponse(BaseModel):
    """Venue details nested in `NextConcertDetailResponse`.

    `city` comes from the venue relationship (the `Venue.city` column),
    not a duplicate field stored on `Concert` itself.
    """

    model_config = ConfigDict(from_attributes=True)

    id: int = Field(..., description="Unique venue identifier")
    name: str = Field(..., description="Venue name")
    city: str = Field(..., description="City the venue is located in")


class NextConcertDetailResponse(BaseModel):
    """Schema for the next-concert payload returned by `GET /api/v1/concerts/next`.

    Named `NextConcertDetailResponse` rather than `NextConcertResponse` to
    avoid colliding with the unrelated, already-shipped `NextConcertResponse`
    above (the flat schema used by `GET /api/v1/tours/{id}/next`, added for
    issue #1005); the two endpoints need different payload shapes. `title`
    is sourced from the concert's parent tour, matching the convention used
    by `ConcertSummary`/`ConcertWeekItem`. `start_datetime` is always
    serialized as ISO-8601 UTC, regardless of the naive (assumed UTC) or
    aware value stored in the database.
    """

    model_config = ConfigDict(from_attributes=True, populate_by_name=True)

    id: int = Field(..., description="Unique concert identifier")
    title: str = Field(
        ..., validation_alias=AliasPath("tour", "name"), description="Title of the tour this concert belongs to"
    )
    start_datetime: datetime = Field(
        ..., validation_alias="date_time", description="Concert start date and time, in ISO-8601 UTC"
    )
    status: ConcertStatus = Field(..., description="Concert lifecycle status")
    venue: NextConcertVenueResponse = Field(..., description="Venue hosting this concert")

    @field_serializer("start_datetime")
    def serialize_start_datetime_as_utc(self, value: datetime) -> str:
        """Render `start_datetime` as ISO-8601 UTC, treating a naive value
        as already being UTC rather than the local timezone."""
        if value.tzinfo is None:
            value = value.replace(tzinfo=timezone.utc)
        else:
            value = value.astimezone(timezone.utc)
        return value.isoformat().replace("+00:00", "Z")


class ConcertSummary(BaseModel):
    """Minimal read-only summary of a concert, for listing a venue's
    concerts.

    `title` is sourced from the concert's parent tour (`Concert` has no
    title column of its own), matching the pattern used by
    `SoldOutConcertRead`/`VenueConcertRead`. `status` is derived from
    `is_cancelled` via its `validation_alias`, matching this endpoint's
    existing contract (unlike `ConcertResponse.status`, which reads the
    model's own `status` column directly).
    """

    model_config = ConfigDict(from_attributes=True, populate_by_name=True)

    id: int = Field(..., description="Unique concert identifier")
    title: str = Field(
        ..., validation_alias=AliasPath("tour", "name"), description="Title of the tour this concert belongs to"
    )
    venue_id: int = Field(..., description="ID of the venue hosting this concert")
    start_datetime: datetime = Field(
        ..., validation_alias="date_time", description="Concert start date and time"
    )
    status: ConcertStatus = Field(
        ..., validation_alias="is_cancelled", description="Concert status, derived from `is_cancelled`"
    )

    @field_validator("status", mode="before")
    @classmethod
    def derive_status_from_is_cancelled(cls, v):
        """Map the model's `is_cancelled` boolean to a `ConcertStatus`."""
        return ConcertStatus.cancelled if v else ConcertStatus.scheduled


class ConcertWeekItem(BaseModel):
    """Read schema for a single entry in `GET /api/v1/concerts/week`.

    `title` mirrors the convention used by `ConcertSummary`/`SoldOutConcertRead`:
    sourced from the concert's parent tour, since `Concert` has no title column
    of its own. `venue_name`/`venue_city` reuse the `Concert.venue_name`/
    `Concert.venue_city` properties (which already flatten the related `Venue`)
    rather than nesting the whole venue. Both are required (not `Optional`):
    those properties return `None` when no venue is attached, and the
    validator below turns that into a clear error instead of silently
    serialising `venue_name: null`.
    """

    model_config = ConfigDict(from_attributes=True, populate_by_name=True)

    id: int = Field(..., description="Unique concert identifier")
    title: str = Field(
        ..., validation_alias=AliasPath("tour", "name"), description="Title of the tour this concert belongs to"
    )
    start_date: datetime = Field(
        ..., validation_alias="date_time", description="Concert start date and time"
    )
    status: ConcertStatus = Field(..., description="Concert lifecycle status")
    venue_name: str = Field(..., description="Name of the venue hosting this concert")
    venue_city: str = Field(..., description="City of the venue hosting this concert")

    @field_validator("venue_name", "venue_city", mode="before")
    @classmethod
    def reject_missing_venue(cls, v):
        """Raise a clear error instead of silently serialising `None` when
        the concert has no venue attached."""
        if v is None:
            raise ValueError("concert has no associated venue")
        return v


class ConcertVenueRead(BaseModel):
    """Minimal venue details embedded in `ArtistConcertRead`."""

    model_config = ConfigDict(from_attributes=True)

    id: int = Field(..., description="Unique venue identifier")
    name: str = Field(..., description="Venue name")
    city: str = Field(..., description="City the venue is located in")


class ArtistConcertRead(BaseModel):
    """Read-only schema for a concert nested under `GET /api/v1/artists/{id}/concerts`.

    `date` is sourced from the `Concert.date_time` column via
    `validation_alias`, since `Concert` has no separate `date` column.
    Deliberately excludes `is_cancelled`/`cancellation_reason`: filtering
    out cancelled concerts is the endpoint's responsibility, not this
    schema's.
    """

    model_config = ConfigDict(from_attributes=True, populate_by_name=True)

    id: int = Field(..., description="Unique concert identifier")
    date: datetime = Field(..., validation_alias="date_time", description="Concert date and time")
    venue: ConcertVenueRead = Field(..., description="Venue hosting this concert")


class SoldOutConcertVenue(BaseModel):
    """Minimal venue summary embedded in `SoldOutConcertRead`."""

    model_config = ConfigDict(from_attributes=True)

    id: int = Field(..., description="Unique venue identifier")
    name: str = Field(..., description="Venue name")
    city: str = Field(..., description="City the venue is located in")


class SoldOutConcertRead(BaseModel):
    """Schema for a single entry in the sold-out concerts listing.

    `title` is sourced from the concert's parent tour, since `Concert`
    itself has no title field. `capacity` is the hosting venue's capacity.
    `tickets_remaining` is forced to 0 regardless of the value derived from
    the ORM object, since every concert in this listing is sold out by
    definition.
    """

    model_config = ConfigDict(from_attributes=True, populate_by_name=True)

    id: int = Field(..., description="Unique concert identifier")
    title: str = Field(
        ..., validation_alias=AliasPath("tour", "name"), description="Title of the tour this concert belongs to"
    )
    start_datetime: datetime = Field(..., validation_alias="date_time", description="Concert date and time")
    venue: SoldOutConcertVenue = Field(..., description="Venue hosting this concert")
    capacity: int = Field(..., validation_alias=AliasPath("venue", "capacity"), description="Venue capacity")
    tickets_sold: int = Field(..., description="Number of tickets sold")
    tickets_remaining: int = Field(..., description="Tickets remaining; always 0 for this sold-out listing")

    @field_validator("tickets_remaining", mode="before")
    @classmethod
    def force_tickets_remaining_to_zero(cls, v):
        """Ignore whatever value is supplied; this listing only ever
        contains sold-out concerts, so remaining tickets is always 0."""
        return 0


class ConcertOut(BaseModel):
    """Read-only response schema for `GET /api/concerts/upcoming`.

    `title` is sourced from the concert's parent tour, since `Concert` has
    no title column of its own, matching the pattern used by
    `ConcertSummary`/`ConcertWeekItem`/`SoldOutConcertRead`. `date` is
    sourced from the `Concert.date_time` column via `validation_alias`,
    exposing only the calendar date (not the time of day) it carries.
    """

    model_config = ConfigDict(from_attributes=True, populate_by_name=True)

    id: int = Field(..., description="Unique concert identifier")
    title: str = Field(
        ..., validation_alias=AliasPath("tour", "name"), description="Title of the tour this concert belongs to"
    )
    date: _ConcertOutDate = Field(..., validation_alias="date_time", description="Concert date")
    venue_id: int = Field(..., description="ID of the venue hosting this concert")

    @field_validator("date", mode="before")
    @classmethod
    def extract_date_from_date_time(cls, v):
        """Reduce `Concert.date_time` (a `datetime`) to its calendar date,
        since pydantic otherwise rejects a `datetime` with a non-midnight
        time when validating a `date` field."""
        return v.date() if isinstance(v, datetime) else v
