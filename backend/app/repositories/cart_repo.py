from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from backend.app.models.entities import Cart, CartItem, Dish


def get_active_cart(db: Session, user_id: str) -> Cart | None:
    stmt = (
        select(Cart)
        .options(
            joinedload(Cart.items).joinedload(CartItem.dish).joinedload(Dish.restaurant)
        )
        .where(Cart.user_id == user_id, Cart.status == "ACTIVE")
        .order_by(Cart.updated_at.desc())
        .execution_options(populate_existing=True)
    )
    return db.execute(stmt).unique().scalars().first()


def get_or_create_active_cart(db: Session, user_id: str) -> Cart:
    cart = get_active_cart(db, user_id)
    if cart is not None:
        return cart
    cart = Cart(user_id=user_id, status="ACTIVE")
    db.add(cart)
    db.flush()
    return cart


def get_cart_item_for_user(db: Session, user_id: str, item_id: str) -> CartItem | None:
    stmt = (
        select(CartItem)
        .join(Cart, CartItem.cart_id == Cart.id)
        .options(
            joinedload(CartItem.cart),
            joinedload(CartItem.dish).joinedload(Dish.restaurant),
        )
        .where(CartItem.id == item_id, Cart.user_id == user_id, Cart.status == "ACTIVE")
    )
    return db.execute(stmt).scalar_one_or_none()
