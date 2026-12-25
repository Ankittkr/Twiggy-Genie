from __future__ import annotations

from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload

from backend.app.models.entities import Dish, Restaurant


def get_restaurant_by_id(db: Session, restaurant_id: str) -> Restaurant | None:
    return db.get(Restaurant, restaurant_id)


def get_dish_by_id(db: Session, dish_id: str) -> Dish | None:
    stmt = select(Dish).options(joinedload(Dish.restaurant)).where(Dish.id == dish_id)
    return db.execute(stmt).scalar_one_or_none()


def list_restaurants(
    db: Session,
    *,
    city: str | None = None,
    cuisine: str | None = None,
    query: str | None = None,
    is_open: bool | None = None,
    min_rating: float | None = None,
    price_band: int | None = None,
    page: int = 1,
    page_size: int = 20,
) -> tuple[list[Restaurant], int]:
    stmt = select(Restaurant)
    count_stmt = select(func.count(Restaurant.id))

    if city:
        cond = func.lower(Restaurant.city) == city.strip().lower()
        stmt = stmt.where(cond)
        count_stmt = count_stmt.where(cond)
    if cuisine:
        pattern = f"%{cuisine.strip().lower()}%"
        cond = func.lower(Restaurant.cuisine).like(pattern)
        stmt = stmt.where(cond)
        count_stmt = count_stmt.where(cond)
    if query:
        pattern = f"%{query.strip().lower()}%"
        cond = func.lower(Restaurant.name).like(pattern) | func.lower(Restaurant.cuisine).like(pattern)
        stmt = stmt.where(cond)
        count_stmt = count_stmt.where(cond)
    if is_open is not None:
        stmt = stmt.where(Restaurant.is_open == is_open)
        count_stmt = count_stmt.where(Restaurant.is_open == is_open)
    if min_rating is not None:
        stmt = stmt.where(Restaurant.rating >= min_rating)
        count_stmt = count_stmt.where(Restaurant.rating >= min_rating)
    if price_band is not None:
        stmt = stmt.where(Restaurant.price_band <= price_band)
        count_stmt = count_stmt.where(Restaurant.price_band <= price_band)

    total = int(db.execute(count_stmt).scalar_one())
    stmt = stmt.order_by(Restaurant.is_open.desc(), Restaurant.rating.desc(), Restaurant.id.asc())
    stmt = stmt.offset((page - 1) * page_size).limit(page_size)
    rows = list(db.execute(stmt).scalars().all())
    return rows, total


def list_dishes_for_restaurant(
    db: Session,
    restaurant_id: str,
    *,
    veg_types: list[str] | None = None,
    jain_only: bool = False,
    max_price: float | None = None,
    min_spice: int | None = None,
    max_spice: int | None = None,
    query: str | None = None,
) -> list[Dish]:
    stmt = select(Dish).where(Dish.restaurant_id == restaurant_id)
    if veg_types:
        stmt = stmt.where(Dish.veg_type.in_(veg_types))
    if jain_only:
        stmt = stmt.where(Dish.jain_friendly.is_(True))
    if max_price is not None:
        stmt = stmt.where(Dish.price <= Decimal(str(max_price)))
    if min_spice is not None:
        stmt = stmt.where(Dish.spice_level >= min_spice)
    if max_spice is not None:
        stmt = stmt.where(Dish.spice_level <= max_spice)
    if query:
        pattern = f"%{query.strip().lower()}%"
        stmt = stmt.where(func.lower(Dish.name).like(pattern))
    stmt = stmt.order_by(Dish.rating.desc(), Dish.price.asc(), Dish.id.asc())
    return list(db.execute(stmt).scalars().all())


def search_dishes_in_city(
    db: Session,
    *,
    city: str | None = None,
    query: str | None = None,
    veg_types: list[str] | None = None,
    jain_only: bool = False,
    max_price: float | None = None,
    min_spice: int | None = None,
    is_open: bool = True,
    limit: int = 100,
) -> list[Dish]:
    stmt = select(Dish).join(Restaurant, Dish.restaurant_id == Restaurant.id).options(joinedload(Dish.restaurant))
    if city:
        stmt = stmt.where(func.lower(Restaurant.city) == city.strip().lower())
    if is_open:
        stmt = stmt.where(Restaurant.is_open.is_(True))
    if veg_types:
        stmt = stmt.where(Dish.veg_type.in_(veg_types))
    if jain_only:
        stmt = stmt.where(Dish.jain_friendly.is_(True))
    if max_price is not None:
        stmt = stmt.where(Dish.price <= Decimal(str(max_price)))
    if min_spice is not None:
        stmt = stmt.where(Dish.spice_level >= min_spice)
    if query:
        pattern = f"%{query.strip().lower()}%"
        stmt = stmt.where(func.lower(Dish.name).like(pattern))
    stmt = stmt.order_by(Dish.rating.desc(), Dish.price.asc()).limit(limit)
    return list(db.execute(stmt).scalars().all())
