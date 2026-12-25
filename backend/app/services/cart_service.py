from __future__ import annotations

from sqlalchemy.orm import Session

from backend.app.models.entities import Cart, CartItem, UserProfile
from backend.app.repositories import cart_repo, catalog_repo, user_repo
from backend.app.schemas.cart import CartItemRead, CartRead
from backend.app.services.guardrails import (
    GuardrailViolation,
    compute_cart_hash,
    compute_totals,
    validate_dish_for_profile,
)


def _require_profile(db: Session, user_id: str) -> UserProfile:
    profile = user_repo.get_profile_by_user_id(db, user_id)
    if profile is None:
        raise GuardrailViolation("PROFILE_NOT_FOUND", "User profile not found.", status_code=404)
    return profile


def build_cart_read(cart: Cart, profile: UserProfile) -> CartRead:
    items_out: list[CartItemRead] = []
    total_inputs = []
    hash_inputs = []
    warnings: list[str] = []
    restaurant_id: str | None = None
    restaurant_name: str | None = None
    restaurant_is_open: bool | None = None

    for ci in cart.items:
        dish = ci.dish
        rest = dish.restaurant
        unit_price = dish.price
        line_total = unit_price * ci.quantity
        total_inputs.append((unit_price, ci.quantity))
        hash_inputs.append((dish.id, ci.quantity, unit_price))

        if restaurant_id is None and rest is not None:
            restaurant_id = rest.id
            restaurant_name = rest.name
            restaurant_is_open = rest.is_open
            if not rest.is_open:
                warnings.append(f"Restaurant '{rest.name}' is currently closed.")

        vr = validate_dish_for_profile(dish, profile, check_restaurant_open=False)
        warnings.extend(vr.warnings)

        items_out.append(
            CartItemRead(
                id=ci.id,
                dish_id=dish.id,
                dish_name=dish.name,
                restaurant_id=dish.restaurant_id,
                restaurant_name=rest.name if rest else "",
                veg_type=dish.veg_type,
                jain_friendly=dish.jain_friendly,
                spice_level=dish.spice_level,
                allergens=list(dish.allergens) if dish.allergens is not None else None,
                quantity=ci.quantity,
                unit_price=float(unit_price),
                line_total=float(line_total),
                prep_minutes=dish.prep_minutes,
                created_at=ci.created_at,
            )
        )

    subtotal, delivery_fee, total, within_budget, requires_high_value, total_warnings = (
        compute_totals(total_inputs, budget=profile.budget)
    )
    warnings.extend(total_warnings)

    return CartRead(
        cart_id=cart.id,
        status=cart.status,
        restaurant_id=restaurant_id,
        restaurant_name=restaurant_name,
        restaurant_is_open=restaurant_is_open,
        items=items_out,
        item_count=sum(i.quantity for i in items_out),
        subtotal=float(subtotal),
        delivery_fee=float(delivery_fee),
        total=float(total),
        budget=float(profile.budget) if profile.budget is not None else None,
        within_budget=within_budget,
        requires_high_value_confirm=requires_high_value,
        cart_hash=compute_cart_hash(cart.id, hash_inputs),
        warnings=list(dict.fromkeys(warnings)),
        updated_at=cart.updated_at,
    )


def get_cart(db: Session, user_id: str) -> CartRead:
    profile = _require_profile(db, user_id)
    cart = cart_repo.get_or_create_active_cart(db, user_id)
    db.commit()
    cart = cart_repo.get_active_cart(db, user_id) or cart
    return build_cart_read(cart, profile)


def add_item_to_cart(db: Session, user_id: str, dish_id: str, quantity: int) -> CartRead:
    if quantity <= 0:
        raise GuardrailViolation("INVALID_QUANTITY", "Quantity must be at least 1.", status_code=400)

    profile = _require_profile(db, user_id)
    dish = catalog_repo.get_dish_by_id(db, dish_id)
    if dish is None:
        raise GuardrailViolation("DISH_NOT_FOUND", f"Dish '{dish_id}' not found.", status_code=404)

    vr = validate_dish_for_profile(dish, profile, check_restaurant_open=True, restaurant=dish.restaurant)
    if not vr.ok:
        raise GuardrailViolation(
            "GUARDRAIL_REJECTED",
            " ".join(vr.reasons),
            status_code=400,
            details={"reasons": vr.reasons, "dish_id": dish.id},
        )

    cart = cart_repo.get_or_create_active_cart(db, user_id)
    # Single-restaurant cart enforcement
    existing_rest_ids = {ci.dish.restaurant_id for ci in cart.items}
    if existing_rest_ids and dish.restaurant_id not in existing_rest_ids:
        existing_rest = cart.items[0].dish.restaurant.name if cart.items else next(iter(existing_rest_ids))
        raise GuardrailViolation(
            "DIFFERENT_RESTAURANT",
            (
                f"Your cart already contains items from '{existing_rest}'. "
                "Please remove existing items before adding dishes from a different restaurant."
            ),
            status_code=409,
        )

    existing_item = next((ci for ci in cart.items if ci.dish_id == dish.id), None)
    if existing_item is not None:
        new_qty = existing_item.quantity + quantity
        if new_qty > 50:
            raise GuardrailViolation("MAX_QUANTITY_EXCEEDED", "Maximum quantity per dish is 50.", status_code=400)
        existing_item.quantity = new_qty
        existing_item.unit_price_snapshot = dish.price
    else:
        db.add(
            CartItem(
                cart_id=cart.id,
                dish_id=dish.id,
                quantity=quantity,
                unit_price_snapshot=dish.price,
            )
        )

    db.commit()
    db.expire_all()
    refreshed = cart_repo.get_active_cart(db, user_id)
    assert refreshed is not None
    return build_cart_read(refreshed, profile)


def update_cart_item(db: Session, user_id: str, item_id: str, quantity: int) -> CartRead:
    profile = _require_profile(db, user_id)
    item = cart_repo.get_cart_item_for_user(db, user_id, item_id)
    if item is None:
        raise GuardrailViolation("CART_ITEM_NOT_FOUND", "Cart item not found.", status_code=404)

    if quantity <= 0:
        db.delete(item)
        db.commit()
    else:
        vr = validate_dish_for_profile(
            item.dish, profile, check_restaurant_open=True, restaurant=item.dish.restaurant
        )
        if not vr.ok:
            raise GuardrailViolation(
                "GUARDRAIL_REJECTED",
                " ".join(vr.reasons),
                status_code=400,
                details={"reasons": vr.reasons},
            )
        item.quantity = quantity
        item.unit_price_snapshot = item.dish.price
        db.commit()

    refreshed = cart_repo.get_or_create_active_cart(db, user_id)
    db.commit()
    db.expire_all()
    loaded = cart_repo.get_active_cart(db, user_id) or refreshed
    return build_cart_read(loaded, profile)


def remove_cart_item(db: Session, user_id: str, item_id: str) -> CartRead:
    return update_cart_item(db, user_id, item_id, 0)
