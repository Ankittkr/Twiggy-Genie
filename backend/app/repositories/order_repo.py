from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from backend.app.models.entities import Confirmation, Order


def get_confirmation_by_id(db: Session, confirmation_id: str, *, for_update: bool = False) -> Confirmation | None:
    stmt = select(Confirmation).where(Confirmation.confirmation_id == confirmation_id)
    if for_update:
        # Use row-level lock on PostgreSQL (SQLite safely ignores FOR UPDATE)
        bind = db.get_bind()
        if bind is not None and bind.dialect.name != "sqlite":
            stmt = stmt.with_for_update()
    return db.execute(stmt).scalar_one_or_none()


def get_order_for_user(db: Session, user_id: str, order_id: str) -> Order | None:
    stmt = (
        select(Order)
        .options(
            joinedload(Order.items),
            joinedload(Order.events),
            joinedload(Order.restaurant),
        )
        .where(Order.id == order_id, Order.user_id == user_id)
    )
    return db.execute(stmt).unique().scalar_one_or_none()


def list_orders_for_user(db: Session, user_id: str) -> list[Order]:
    stmt = (
        select(Order)
        .options(
            joinedload(Order.items),
            joinedload(Order.events),
            joinedload(Order.restaurant),
        )
        .where(Order.user_id == user_id)
        .order_by(Order.created_at.desc())
    )
    return list(db.execute(stmt).unique().scalars().all())
