"""Tour CRUD endpoints."""

from datetime import datetime
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, Response
from pydantic import ValidationError
from sqlalchemy import case, func
from sqlalchemy.orm import Session, joinedload, selectinload

from ..database import get_db, get_reference_time
from ..models import Concert, Tour, Venue
from ..schemas import (
    ConcertResponse,
    TourCancelRequest,
    TourCancelResponse,
    TourCitiesResponse,
    TourCreate,
    TourUpdate,
    TourOccupancyResponse,
    TourRead,
    TourRename,
    TourResponse,
    TourSearchQuery,
    SoldOutTourRead,
    TourSpanRead,
    TourStatus,
    TourSummary,
    TourSummaryRead,
    TourRevenueReport,
)
from ..schemas.concert import NextConcertResponse
from ..services.calendar_service import build_tour_calendar
from ..services.exceptions import NoUpcomingConcert, TourNotFound
from ..services.occupancy import TourNotFoundError as OccupancyTourNotFoundError, get_tour_occupancy
from ..services.revenue_service import get_tour_revenue
from ..services.tour_service import (
    TourConflictError,
    TourNotFoundError,
    cancel_tour,
    duplicate_tour,
    get_next_concert,
    get_sold_out_tours,
    get_tour_cities,
    get_tour_span,
    list_cancelled_tours,
    list_tours,
    search_tours_by_artist,
    uncancel_tour,
)

router = APIRouter(prefix="/api/v1/tours", tags=["tours"])


@router.post("/", response_model=TourResponse, status_code=201)
def create_tour(tour: TourCreate, db: Session = Depends(get_db)):
    """Create a new tour."""
    db_tour = Tour(
        name=tour.name,
        artist=tour.artist,
        description=tour.description,
        start_date=tour.start_date,
        end_date=tour.end_date,
        status=tour.status
    )
    db.add(db_tour)
    db.commit()
    db.refresh(db_tour)
    return db_tour


@router.get("/", response_model=List[TourResponse])
def get_tours(
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=1000),
    status: Optional[TourStatus] = Query(None, description="Filter tours by status"),
    db: Session = Depends(get_db)
):
    """Retrieve all tours with pagination, optionally filtered by status.

    `status`, when given, must be a `TourStatus` member (`planned`,
    `active`, or `completed`); FastAPI's own request-validation handler
    rejects anything else (including an empty string or mismatched case)
    with a 422 naming `status`, before this body ever runs. Returns 200
    with an empty list when a valid status matches no tour, never 404.
    """
    tours = list_tours(db, status)
    return tours[skip: skip + limit]


@router.get("/search", response_model=List[TourRead])
def search_tours_by_artist_endpoint(
    artist: str = Query(..., min_length=1, description="Artist name to search tours by"),
    db: Session = Depends(get_db),
):
    """Search tours whose artist contains the given text, case-insensitively
    and by substring. Returns 200 with an empty list when nothing matches
    (never 404).
    """
    try:
        query = TourSearchQuery(artist=artist)
    except ValidationError as exc:
        raise HTTPException(status_code=422, detail=exc.errors())
    return search_tours_by_artist(db, query.artist)


@router.get("/sold-out", response_model=List[SoldOutTourRead])
def get_sold_out_tours_endpoint(db: Session = Depends(get_db)):
    """Retrieve tours where every non-cancelled concert is sold out."""
    return get_sold_out_tours(db)


@router.get("/cancelled", response_model=List[TourSummaryRead])
def list_cancelled_tours_endpoint(db: Session = Depends(get_db)):
    """Retrieve every cancelled tour with its concert count, ordered by
    most recently started first. Returns an empty list when no tour is
    cancelled.
    """
    return list_cancelled_tours(db)


@router.get("/{tour_id}", response_model=TourResponse)
def get_tour(tour_id: int, db: Session = Depends(get_db)):
    """Retrieve a specific tour by ID."""
    tour = db.query(Tour).filter(Tour.id == tour_id).first()
    if not tour:
        raise HTTPException(status_code=404, detail="Tour not found")
    return tour


@router.get("/{tour_id}/dates", response_model=List[ConcertResponse])
def get_tour_dates(
    tour_id: int,
    db: Session = Depends(get_db),
    reference_time: datetime = Depends(get_reference_time),
):
    """Retrieve a tour's concerts in chronological order.

    Upcoming concerts (today or later, compared by calendar date against
    `reference_time`) come first, soonest first. Past concerts are appended
    afterward, oldest first, so the full list stays chronological end to
    end. Returns 404 if the tour doesn't exist, or an empty list if it has
    no concerts.
    """
    tour_exists = db.query(Tour.id).filter(Tour.id == tour_id).first()
    if not tour_exists:
        raise HTTPException(status_code=404, detail="Tour not found")

    is_past = case(
        (func.date(Concert.date_time) < func.date(reference_time), 1),
        else_=0,
    )
    concerts = (
        db.query(Concert)
        .options(joinedload(Concert.venue))
        .filter(Concert.tour_id == tour_id)
        # Concert.id is a tiebreaker so concerts sharing the same date_time
        # still come back in a stable, deterministic order.
        .order_by(is_past, Concert.date_time, Concert.id)
        .all()
    )
    return concerts


@router.get(
    "/{tour_id}/next",
    response_model=NextConcertResponse,
    responses={
        404: {
            "description": "Tour not found, or tour has no upcoming concert",
            "content": {
                "application/json": {
                    "examples": {
                        "tour_not_found": {
                            "summary": "Tour not found",
                            "value": {"detail": "Tour 999 not found"},
                        },
                        "no_upcoming_concert": {
                            "summary": "Tour has no upcoming concert",
                            "value": {"detail": "Tour 999 has no upcoming concert"},
                        },
                    }
                }
            },
        },
    },
)
def get_next_concert_endpoint(tour_id: int, db: Session = Depends(get_db)):
    """Retrieve a tour's next non-cancelled, upcoming concert.

    Returns 404 if the tour doesn't exist, or if it exists but has no
    concert left to come (no concerts at all, or only past/cancelled ones).
    """
    try:
        return get_next_concert(db, tour_id)
    except TourNotFound:
        raise HTTPException(status_code=404, detail=f"Tour {tour_id} not found")
    except NoUpcomingConcert:
        raise HTTPException(status_code=404, detail=f"Tour {tour_id} has no upcoming concert")


@router.get("/{tour_id}/summary", response_model=TourSummary)
def get_tour_summary(tour_id: int, db: Session = Depends(get_db)):
    """Retrieve aggregate stats for a tour's dates.

    Returns 404 if the tour doesn't exist. A tour with no concerts yields
    a zeroed-out summary with null first/last dates.
    """
    tour_exists = db.query(Tour.id).filter(Tour.id == tour_id).first()
    if not tour_exists:
        raise HTTPException(status_code=404, detail="Tour not found")

    date_count, first_date, last_date = (
        db.query(
            func.count(Concert.id),
            func.min(Concert.date_time),
            func.max(Concert.date_time),
        )
        .filter(Concert.tour_id == tour_id)
        .one()
    )
    distinct_city_count = (
        db.query(Venue.city)
        .join(Concert, Concert.venue_id == Venue.id)
        .filter(Concert.tour_id == tour_id)
        .distinct()
        .count()
    )

    return TourSummary(
        tour_id=tour_id,
        date_count=date_count,
        first_date=first_date.date() if first_date else None,
        last_date=last_date.date() if last_date else None,
        distinct_city_count=distinct_city_count,
    )


@router.get("/{tour_id}/span", response_model=TourSpanRead)
def get_tour_span_endpoint(tour_id: int, db: Session = Depends(get_db)):
    """Retrieve a tour's date span, derived from its non-cancelled concerts.

    Returns 404 if the tour doesn't exist. A tour with zero non-cancelled
    concerts yields a response with all-null fields.
    """
    try:
        span = get_tour_span(tour_id, db)
    except TourNotFoundError:
        raise HTTPException(status_code=404, detail="Tour not found")
    return TourSpanRead(
        first_concert_date=span.first_date,
        last_concert_date=span.last_date,
        duration_days=span.days_between,
    )


@router.get("/{tour_id}/cities", response_model=TourCitiesResponse)
def get_tour_cities_endpoint(tour_id: int, db: Session = Depends(get_db)):
    """Retrieve the distinct cities a tour passes through, in date order.

    Returns 404 if the tour doesn't exist.
    """
    cities = get_tour_cities(db, tour_id)
    if cities is None:
        raise HTTPException(status_code=404, detail="Tour not found")
    return TourCitiesResponse(tour_id=tour_id, cities=cities)


@router.get("/{tour_id}/calendar.ics")
def get_tour_calendar(tour_id: int, db: Session = Depends(get_db)):
    """Retrieve a tour's concerts as a downloadable iCalendar (.ics) feed.

    Returns 404 if the tour doesn't exist. A tour with no concerts yields a
    valid calendar with zero events.
    """
    tour = (
        db.query(Tour)
        .options(selectinload(Tour.concerts).joinedload(Concert.venue))
        .filter(Tour.id == tour_id)
        .first()
    )
    if not tour:
        raise HTTPException(status_code=404, detail="Tour not found")

    ics_bytes = build_tour_calendar(tour)
    return Response(
        content=ics_bytes,
        media_type="text/calendar",
        headers={"Content-Disposition": f'attachment; filename="tour-{tour_id}.ics"'},
    )


@router.get("/{tour_id}/revenue", response_model=TourRevenueReport)
def get_tour_revenue_endpoint(tour_id: int, db: Session = Depends(get_db)):
    """Retrieve total ticket revenue for a tour and the concert count it covers.

    Returns 404 if the tour doesn't exist.
    """
    result = get_tour_revenue(db, tour_id)
    if result is None:
        raise HTTPException(status_code=404, detail="Tour not found")
    return result


@router.get("/{tour_id}/occupancy", response_model=TourOccupancyResponse)
def get_tour_occupancy_endpoint(tour_id: int, db: Session = Depends(get_db)):
    """Retrieve ticket occupancy for a tour, aggregated over its non-cancelled concerts.

    Returns 404 if the tour doesn't exist.
    """
    try:
        result = get_tour_occupancy(db, tour_id)
    except OccupancyTourNotFoundError:
        raise HTTPException(status_code=404, detail="Tour not found")
    return TourOccupancyResponse(
        tickets_sold=result.tickets_sold,
        total_capacity=result.total_capacity,
        percentage_sold=result.percentage_sold,
    )


@router.post("/{tour_id}/cancel", response_model=TourCancelResponse)
def cancel_tour_endpoint(
    tour_id: int,
    payload: TourCancelRequest,
    db: Session = Depends(get_db),
    reference_time: datetime = Depends(get_reference_time),
):
    """Cancel every upcoming, not-yet-cancelled concert on a tour.

    Returns 404 if the tour doesn't exist. Past concerts and concerts
    already marked cancelled are left untouched. A concert scheduled on
    the same calendar day as `reference_time` is treated as upcoming
    (the same-day boundary is inclusive). Returns the tour id and the
    count of concerts newly cancelled by this call.
    """
    try:
        cancelled_count = cancel_tour(db, tour_id, payload.reason, reference_time)
    except TourNotFoundError:
        raise HTTPException(status_code=404, detail="Tour not found")
    return TourCancelResponse(tour_id=tour_id, cancelled_count=cancelled_count)


@router.post(
    "/{tour_id}/uncancel",
    response_model=TourResponse,
    responses={
        404: {"description": "Tour not found"},
        409: {"description": "Tour is not cancelled"},
    },
)
def uncancel_tour_endpoint(tour_id: int, db: Session = Depends(get_db)):
    """Restore a cancelled tour to `planned`, along with any concerts that
    were cancelled alongside it.

    Returns 404 if the tour doesn't exist, 409 if the tour isn't currently
    cancelled.
    """
    try:
        return uncancel_tour(db, tour_id)
    except TourNotFoundError:
        raise HTTPException(status_code=404, detail="Tour not found")
    except TourConflictError as exc:
        raise HTTPException(status_code=409, detail=str(exc))


@router.post("/{tour_id}/duplicate", response_model=TourResponse, status_code=201)
def duplicate_tour_endpoint(tour_id: int, db: Session = Depends(get_db)):
    """Duplicate a tour as a new `planned` tour with no concerts.

    Returns 404 if the source tour doesn't exist.
    """
    duplicate = duplicate_tour(db, tour_id)
    if duplicate is None:
        raise HTTPException(status_code=404, detail="Tour not found")
    return duplicate


@router.patch("/{tour_id}", response_model=TourResponse, status_code=200)
def rename_tour(tour_id: int, payload: TourRename, db: Session = Depends(get_db)):
    """Rename a tour. Raises 404 when `tour_id` is unknown."""
    tour = db.query(Tour).filter(Tour.id == tour_id).first()
    if not tour:
        raise HTTPException(status_code=404, detail="Tour not found")

    tour.name = payload.name
    db.commit()
    db.refresh(tour)
    return tour


@router.put("/{tour_id}", response_model=TourResponse)
def update_tour(tour_id: int, tour_update: TourUpdate, db: Session = Depends(get_db)):
    """Update an existing tour."""
    tour = db.query(Tour).filter(Tour.id == tour_id).first()
    if not tour:
        raise HTTPException(status_code=404, detail="Tour not found")
    
    # Update fields that are provided
    update_data = tour_update.dict(exclude_unset=True)
    for field, value in update_data.items():
        setattr(tour, field, value)
    
    db.commit()
    db.refresh(tour)
    return tour


@router.delete("/{tour_id}", status_code=204)
def delete_tour(tour_id: int, db: Session = Depends(get_db)):
    """Delete a tour."""
    tour = db.query(Tour).filter(Tour.id == tour_id).first()
    if not tour:
        raise HTTPException(status_code=404, detail="Tour not found")
    
    db.delete(tour)
    db.commit()
