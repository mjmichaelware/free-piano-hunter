"""Distance helpers."""

from __future__ import annotations

import math


EARTH_RADIUS_MILES = 3958.8


def haversine_miles(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Return the great-circle distance in miles between two WGS84 points."""
    a1, o1, a2, o2 = map(math.radians, [float(lat1), float(lon1), float(lat2), float(lon2)])
    h = math.sin((a2 - a1) / 2) ** 2 + math.cos(a1) * math.cos(a2) * math.sin((o2 - o1) / 2) ** 2
    return round(EARTH_RADIUS_MILES * 2 * math.asin(min(1.0, math.sqrt(h))), 2)


def in_radius(distance_miles: float | None, radius_miles: float) -> bool:
    """Unknown distances stay in play so a reviewer can still see them."""
    return distance_miles is None or distance_miles <= radius_miles
