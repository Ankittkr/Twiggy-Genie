from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from backend.app.api.deps import get_optional_profile
from backend.app.core.database import get_db
from backend.app.models.entities import UserProfile
from backend.app.schemas.catalog import DishRead, PaginatedResponse, RestaurantRead
from backend.app.services import catalog_service

router = APIRouter(prefix="/api", tags=["Restaurants & Menu"])


@router.get("/restaurants", response_model=PaginatedResponse[RestaurantRead])
def list_restaurants(
    city: str | None = Query(default=None),
    cuisine: str | None = Query(default=None),
    q: str | None = Query(default=None),
    is_open: bool | None = Query(default=None),
    min_rating: float | None = Query(default=None, ge=0, le=5),
    price_band: int | None = Query(default=None, ge=1, le=4),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
    profile: UserProfile | None = Depends(get_optional_profile),
) -> PaginatedResponse[RestaurantRead]:
    return catalog_service.discover_restaurants(
        db,
        profile=profile,
        city=city,
        cuisine=cuisine,
        query=q,
        is_open=is_open,
        min_rating=min_rating,
        price_band=price_band,
        page=page,
        page_size=page_size,
        sanitize_descriptions=False,
    )


@router.get("/restaurants/{restaurant_id}", response_model=RestaurantRead)
def get_restaurant(
    restaurant_id: str,
    db: Session = Depends(get_db),
    profile: UserProfile | None = Depends(get_optional_profile),
) -> RestaurantRead:
    rest = catalog_service.get_restaurant(db, restaurant_id, profile=profile)
    if rest is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Restaurant '{restaurant_id}' not found.",
        )
    return rest


@router.get("/restaurants/{restaurant_id}/menu")
def get_restaurant_menu(
    restaurant_id: str,
    veg_type: str | None = Query(default=None),
    jain_only: bool = Query(default=False),
    exclude_allergens: str | None = Query(
        default=None, description="Comma-separated allergens to exclude."
    ),
    max_price: float | None = Query(default=None, ge=0),
    min_spice: int | None = Query(default=None, ge=0, le=5),
    max_spice: int | None = Query(default=None, ge=0, le=5),
    q: str | None = Query(default=None),
    enforce_profile: bool = Query(default=False),
    db: Session = Depends(get_db),
    profile: UserProfile | None = Depends(get_optional_profile),
) -> dict:
    excluded = (
        [part.strip() for part in exclude_allergens.split(",") if part.strip()]
        if exclude_allergens
        else None
    )
    res = catalog_service.get_restaurant_menu(
        db,
        restaurant_id,
        profile=profile,
        veg_type=veg_type,
        jain_only=jain_only,
        exclude_allergens=excluded,
        max_price=max_price,
        min_spice=min_spice,
        max_spice=max_spice,
        query=q,
        enforce_profile_filters=enforce_profile,
    )
    if res is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Restaurant '{restaurant_id}' not found.",
        )
    rest, dishes = res
    return {"restaurant": rest.model_dump(), "dishes": [d.model_dump() for d in dishes]}


@router.get("/dishes/{dish_id}", response_model=DishRead)
def get_dish(
    dish_id: str,
    db: Session = Depends(get_db),
    profile: UserProfile | None = Depends(get_optional_profile),
) -> DishRead:
    dish = catalog_service.get_dish(db, dish_id, profile=profile)
    if dish is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Dish '{dish_id}' not found.",
        )
    return dish
