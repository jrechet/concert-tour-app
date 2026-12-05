"""Tour-level ticket revenue aggregation."""

from decimal import Decimal
from typing import Optional

from sqlalchemy import func
from sqlalchemy.orm import Session

from ..models import Concert, ConcertStatus, Tour
from ..schemas.tour import TourRevenueReport


def get_tour_revenue(db: Session, tour_id: int) -> Optional[TourRevenueReport]:
    """Compute total ticket revenue for a tour, and the number of concerts
    it was summed over.

    Revenue is `sum(ticket_price * tickets_sold)` across the tour's
    concerts, excluding any whose `status` is `ConcertStatus.cancelled`.
    `concerts_counted` is the number of concerts actually included in that
    sum (cancelled concerts counted towards neither). A concert with a
    NULL `ticket_price` or NULL `tickets_sold` contributes 0 to the sum but
    is still included in `concerts_counted` -- missing ticket data is
    treated as "no revenue yet", not as a reason to drop the concert from
    the count. Computed with a single grouped `SUM`/`COUNT` query rather
    than loading every concert into memory. Returns `None` when no tour
    with `tour_id` exists, so the router can translate that into a 404.
    """
    if db.query(Tour.id).filter(Tour.id == tour_id).first() is None:
        return None

    total_revenue, concerts_counted = (
        db.query(
            func.coalesce(
                func.sum(
                    func.coalesce(Concert.ticket_price, 0)
                    * func.coalesce(Concert.tickets_sold, 0)
                ),
                0,
            ),
            func.count(Concert.id),
        )
        .filter(
            Concert.tour_id == tour_id,
            Concert.status != ConcertStatus.cancelled,
        )
        .first()
    )

    return TourRevenueReport(
        tour_id=tour_id,
        total_revenue=Decimal(total_revenue),
        concerts_counted=concerts_counted,
    )
