from __future__ import annotations

from sqlalchemy.orm import Session

from backend.app.models.entities import Dish, Restaurant, UserProfile
from backend.app.repositories import catalog_repo
from backend.app.schemas.catalog import DishRead, PaginatedResponse, RestaurantRead
from backend.app.services.eta import calculate_eta, haversine_km
from backend.app.services.guardrails import (
    allowed_veg_types_for_diet,
    neutralize_untrusted_text,
    normalize_allergen_list,
    validate_dish_for_profile,
)


def _to_restaurant_read(
    r: Restaurant,
    profile: UserProfile | None = None,
    *,
    sanitize_description: bool = False,
) -> RestaurantRead:
    dist: float | None = None
    if profile and profile.delivery_latitude is not None and profile.delivery_longitude is not None:
        dist = haversine_km(r.latitude, r.longitude, profile.delivery_latitude, profile.delivery_longitude)
    desc = neutralize_untrusted_text(r.description) if sanitize_description else r.description
    return RestaurantRead(
        id=r.id,
        name=r.name,
        city=r.city,
        cuisine=r.cuisine,
        description=desc,
        lat=r.latitude,
        lng=r.longitude,
        rating=r.rating,
        open_hours=r.open_hours,
        is_open=r.is_open,
        price_band=r.price_band,
        description_is_untrusted=True,
        estimated_distance_km=dist,
    )


def _to_dish_read(
    dish: Dish,
    *,
    restaurant: Restaurant | None = None,
    profile: UserProfile | None = None,
) -> DishRead:
    rest = restaurant or dish.restaurant
    eligible: bool | None = None
    reasons: list[str] = []
    if profile is not None:
        vr = validate_dish_for_profile(dish, profile, check_restaurant_open=True, restaurant=rest)
        eligible = vr.ok
        reasons = vr.reasons

    eta_min: int | None = None
    eta_fallback: bool | None = None
    if rest is not None:
        eta = calculate_eta(
            prep_minutes=dish.prep_minutes,
            restaurant_lat=rest.latitude,
            restaurant_lng=rest.longitude,
            user_lat=profile.delivery_latitude if profile else None,
            user_lng=profile.delivery_longitude if profile else None,
        )
        eta_min = eta.estimated_delivery_minutes
        eta_fallback = eta.is_fallback

    return DishRead(
        id=dish.id,
        restaurant_id=dish.restaurant_id,
        restaurant_name=rest.name if rest else None,
        name=dish.name,
        veg_type=dish.veg_type,  # type: ignore[arg-type]
        jain_friendly=dish.jain_friendly,
        spice_level=dish.spice_level,
        allergens=list(dish.allergens) if dish.allergens is not None else None,
        price=float(dish.price),
        prep_minutes=dish.prep_minutes,
        rating=dish.rating,
        allergen_info_missing=dish.allergens is None,
        is_eligible_for_profile=eligible,
        ineligibility_reasons=reasons,
        estimated_eta_minutes=eta_min,
        eta_is_fallback=eta_fallback,
    )


def discover_restaurants(
    db: Session,
    *,
    profile: UserProfile | None = None,
    city: str | None = None,
    cuisine: str | None = None,
    query: str | None = None,
    is_open: bool | None = None,
    min_rating: float | None = None,
    price_band: int | None = None,
    page: int = 1,
    page_size: int = 20,
    sanitize_descriptions: bool = False,
) -> PaginatedResponse[RestaurantRead]:
    effective_city = city or (profile.city if profile else None)
    rows, total = catalog_repo.list_restaurants(
        db,
        city=effective_city,
        cuisine=cuisine,
        query=query,
        is_open=is_open,
        min_rating=min_rating,
        price_band=price_band,
        page=page,
        page_size=page_size,
    )
    items = [
        _to_restaurant_read(r, profile=profile, sanitize_description=sanitize_descriptions)
        for r in rows
    ]
    return PaginatedResponse(
        items=items,
        total=total,
        page=page,
        page_size=page_size,
        has_next=(page * page_size) < total,
    )


def get_restaurant(
    db: Session,
    restaurant_id: str,
    *,
    profile: UserProfile | None = None,
    sanitize_description: bool = False,
) -> RestaurantRead | None:
    rest = catalog_repo.get_restaurant_by_id(db, restaurant_id)
    if rest is None:
        return None
    return _to_restaurant_read(rest, profile=profile, sanitize_description=sanitize_description)


def get_restaurant_menu(
    db: Session,
    restaurant_id: str,
    *,
    profile: UserProfile | None = None,
    veg_type: str | None = None,
    jain_only: bool = False,
    exclude_allergens: list[str] | None = None,
    max_price: float | None = None,
    min_spice: int | None = None,
    max_spice: int | None = None,
    query: str | None = None,
    enforce_profile_filters: bool = False,
) -> tuple[RestaurantRead, list[DishRead]] | None:
    rest = catalog_repo.get_restaurant_by_id(db, restaurant_id)
    if rest is None:
        return None

    veg_types: list[str] | None = None
    effective_jain = jain_only
    if enforce_profile_filters and profile is not None:
        veg_types = allowed_veg_types_for_diet(profile.diet)
        if profile.diet == "jain":
            effective_jain = True
    elif veg_type:
        veg_types = [veg_type.strip().lower()]

    dishes = catalog_repo.list_dishes_for_restaurant(
        db,
        restaurant_id,
        veg_types=veg_types,
        jain_only=effective_jain,
        max_price=max_price,
        min_spice=min_spice,
        max_spice=max_spice,
        query=query,
    )

    blocked_allergens = normalize_allergen_list(exclude_allergens)
    if enforce_profile_filters and profile is not None:
        blocked_allergens |= normalize_allergen_list(profile.allergens)

    result: list[DishRead] = []
    for dish in dishes:
        if blocked_allergens:
            if dish.allergens is None:
                continue
            if blocked_allergens & normalize_allergen_list(dish.allergens):
                continue
        result.append(_to_dish_read(dish, restaurant=rest, profile=profile))

    return _to_restaurant_read(rest, profile=profile, sanitize_description=True), result


def get_dish(
    db: Session,
    dish_id: str,
    *,
    profile: UserProfile | None = None,
) -> DishRead | None:
    dish = catalog_repo.get_dish_by_id(db, dish_id)
    if dish is None:
        return None
    return _to_dish_read(dish, profile=profile)


def search_safe_dishes(
    db: Session,
    *,
    profile: UserProfile,
    query: str | None = None,
    max_price: float | None = None,
    min_spice: int | None = None,
    max_eta_minutes: int | None = None,
    limit: int = 20,
) -> list[DishRead]:
    """Search dishes in user's city strictly enforcing open status, diet, and allergens."""
    veg_types = allowed_veg_types_for_diet(profile.diet)
    dishes = catalog_repo.search_dishes_in_city(
        db,
        city=profile.city,
        query=query,
        veg_types=veg_types,
        jain_only=(profile.diet == "jain"),
        max_price=max_price,
        min_spice=min_spice,
        is_open=True,
        limit=150,
    )
    blocked = normalize_allergen_list(profile.allergens)
    matches: list[DishRead] = []
    for dish in dishes:
        if blocked:
            if dish.allergens is None:
                continue
            if blocked & normalize_allergen_list(dish.allergens):
                continue
        item = _to_dish_read(dish, profile=profile)
        if not item.is_eligible_for_profile:
            continue
        if max_eta_minutes is not None and item.estimated_eta_minutes is not None:
            if item.estimated_eta_minutes > max_eta_minutes:
                continue
        matches.append(item)
        if len(matches) >= limit:
            break
    return matches
