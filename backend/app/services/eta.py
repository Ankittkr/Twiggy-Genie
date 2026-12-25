from __future__ import annotations

import math
from dataclasses import dataclass

from backend.app.core.config import get_settings

EARTH_RADIUS_KM = 6371.0


@dataclass(frozen=True)
class ETAResult:
    estimated_delivery_minutes: int
    max_prep_minutes: int
    estimated_travel_minutes: int
    distance_km: float | None
    is_fallback: bool
    note: str


def haversine_km(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    """Great-circle distance between two lat/lng coordinates in kilometres."""
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    d_phi = math.radians(lat2 - lat1)
    d_lambda = math.radians(lng2 - lng1)

    a = math.sin(d_phi / 2.0) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(d_lambda / 2.0) ** 2
    c = 2.0 * math.atan2(math.sqrt(a), math.sqrt(max(0.0, 1.0 - a)))
    return round(EARTH_RADIUS_KM * c, 2)


def calculate_eta(
    *,
    prep_minutes: int,
    restaurant_lat: float,
    restaurant_lng: float,
    user_lat: float | None = None,
    user_lng: float | None = None,
    avg_speed_kmh: float | None = None,
    fallback_travel_minutes: int | None = None,
) -> ETAResult:
    """
    Calculate delivery ETA = dish prep time + travel time.
    Uses Haversine distance with a configurable average speed (MVP; no live traffic).
    When user coordinates are unavailable, uses an explicitly marked fallback estimate.
    """
    settings = get_settings()
    speed = avg_speed_kmh if avg_speed_kmh is not None else settings.avg_travel_speed_kmh
    fallback_min = (
        fallback_travel_minutes
        if fallback_travel_minutes is not None
        else settings.fallback_travel_minutes
    )
    safe_prep = max(0, int(prep_minutes))

    if user_lat is not None and user_lng is not None and speed > 0:
        distance = haversine_km(restaurant_lat, restaurant_lng, user_lat, user_lng)
        travel = max(1, math.ceil((distance / speed) * 60.0)) if distance > 0 else 1
        return ETAResult(
            estimated_delivery_minutes=safe_prep + travel,
            max_prep_minutes=safe_prep,
            estimated_travel_minutes=travel,
            distance_km=distance,
            is_fallback=False,
            note=(
                f"Estimated using Haversine distance ({distance:.2f} km) at "
                f"{speed:.0f} km/h average speed (no live traffic)."
            ),
        )

    return ETAResult(
        estimated_delivery_minutes=safe_prep + fallback_min,
        max_prep_minutes=safe_prep,
        estimated_travel_minutes=fallback_min,
        distance_km=None,
        is_fallback=True,
        note=(
            f"Delivery coordinates not provided; using fallback travel estimate "
            f"({fallback_min} min) + prep time ({safe_prep} min). No live traffic."
        ),
    )
