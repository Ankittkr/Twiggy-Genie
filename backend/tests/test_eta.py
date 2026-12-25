from __future__ import annotations

from backend.app.services.eta import calculate_eta, haversine_km


def test_haversine_known_distance():
    # Bengaluru MG Road to Koramangala (~5 km)
    d = haversine_km(12.9756, 77.6066, 12.9352, 77.6245)
    assert 4.0 <= d <= 6.0
    assert haversine_km(12.97, 77.59, 12.97, 77.59) == 0.0


def test_eta_with_coords_and_fallback():
    eta = calculate_eta(
        prep_minutes=15,
        restaurant_lat=12.9756,
        restaurant_lng=77.6066,
        user_lat=12.9352,
        user_lng=77.6245,
        avg_speed_kmh=30.0,
    )
    assert not eta.is_fallback
    assert eta.distance_km is not None
    assert eta.estimated_delivery_minutes == 15 + eta.estimated_travel_minutes
    assert "no live traffic" in eta.note.lower()

    fb = calculate_eta(
        prep_minutes=12,
        restaurant_lat=12.9756,
        restaurant_lng=77.6066,
        user_lat=None,
        user_lng=None,
        fallback_travel_minutes=18,
    )
    assert fb.is_fallback
    assert fb.distance_km is None
    assert fb.estimated_delivery_minutes == 30
    assert "fallback" in fb.note.lower()
