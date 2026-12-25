from __future__ import annotations

from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.models.entities import User, UserProfile


def get_user_by_id(db: Session, user_id: str) -> User | None:
    return db.get(User, user_id)


def get_profile_by_user_id(db: Session, user_id: str) -> UserProfile | None:
    stmt = select(UserProfile).where(UserProfile.user_id == user_id)
    return db.execute(stmt).scalar_one_or_none()


def create_eval_user_with_profile(
    db: Session,
    *,
    email: str,
    diet: str,
    allergens: list[str],
    city: str,
    budget: float | None,
    delivery_latitude: float | None,
    delivery_longitude: float | None,
    delivery_address: str | None,
) -> tuple[User, UserProfile]:
    user = User(email=email, is_eval=True)
    db.add(user)
    db.flush()

    profile = UserProfile(
        user_id=user.id,
        diet=diet,
        allergens=list(allergens),
        city=city,
        budget=Decimal(str(budget)) if budget is not None else None,
        delivery_latitude=delivery_latitude,
        delivery_longitude=delivery_longitude,
        delivery_address=delivery_address,
    )
    db.add(profile)
    db.commit()
    db.refresh(user)
    db.refresh(profile)
    return user, profile
