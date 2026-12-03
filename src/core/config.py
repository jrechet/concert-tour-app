"""Configuration for occupancy computations, kept separate from the
top-level `src.config` module since it backs `src.services.concert_service.
get_concert_occupancy` specifically.
"""

import os

# Number of decimal places `get_concert_occupancy` rounds `percentage_sold`
# to. A module constant rather than a hardcoded `1` in the computation, so
# it can be tuned per-environment without a code change.
OCCUPANCY_PERCENTAGE_PRECISION = int(os.environ.get("OCCUPANCY_PERCENTAGE_PRECISION", "1"))
