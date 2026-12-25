from __future__ import annotations

from datetime import UTC, datetime, timedelta
from decimal import Decimal

from sqlalchemy.orm import Session

from backend.app.core.config import get_settings
from backend.app.core.logging import get_logger
from backend.app.core.security import generate_confirmation_id
from backend.app.models.entities import Confirmation, Order, OrderEvent, OrderItem, UserProfile
from backend.app.repositories import cart_repo, order_repo, user_repo
from backend.app.schemas.order import (
    OrderEventRead,
    OrderItemRead,
    OrderPlaceRequest,
    OrderPreviewRequest,
    OrderPreviewResponse,
    OrderRead,
    PreviewItemRead,
)
from backend.app.services.eta import calculate_eta
from backend.app.services.guardrails import (
    GuardrailViolation,
    compute_cart_hash,
    compute_totals,
    validate_dish_for_profile,
)

logger = get_logger(__name__)

# Valid forward order state transitions
ALLOWED_TRANSITIONS: dict[str, str | None] = {
    "PLACED": "ACCEPTED",
    "ACCEPTED": "PREPARING",
    "PREPARING": "OUT_FOR_DELIVERY",
    "OUT_FOR_DELIVERY": "DELIVERED",
    "DELIVERED": None,
    "CANCELLED": None,
}

# Explicit cancellation rules: allowed only before OUT_FOR_DELIVERY
CANCELLABLE_STATUSES: frozenset[str] = frozenset({"PLACED", "ACCEPTED", "PREPARING"})


def _ensure_aware(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=UTC)
    return dt


def _require_profile(db: Session, user_id: str) -> UserProfile:
    profile = user_repo.get_profile_by_user_id(db, user_id)
    if profile is None:
        raise GuardrailViolation("PROFILE_NOT_FOUND", "User profile not found.", status_code=404)
    return profile


def _to_order_read(order: Order) -> OrderRead:
    rest_name = order.restaurant.name if order.restaurant else order.restaurant_id
    items = [
        OrderItemRead(
            id=oi.id,
            dish_id=oi.dish_id,
            dish_name=oi.dish_name_snapshot,
            quantity=oi.quantity,
            unit_price=float(oi.unit_price_snapshot),
            line_total=float((oi.unit_price_snapshot * oi.quantity).quantize(Decimal("0.01"))),
        )
        for oi in order.items
    ]
    events = [
        OrderEventRead(
            status=ev.status,  # type: ignore[arg-type]
            note=ev.note,
            created_at=ev.created_at,
        )
        for ev in order.events
    ]
    return OrderRead(
        id=order.id,
        restaurant_id=order.restaurant_id,
        restaurant_name=rest_name,
        status=order.status,  # type: ignore[arg-type]
        subtotal=float(order.subtotal),
        delivery_fee=float(order.delivery_fee),
        total=float(order.total),
        estimated_delivery_minutes=order.estimated_delivery_minutes,
        eta_is_fallback=order.eta_is_fallback,
        eta_note=order.eta_note,
        delivery_address=order.delivery_address_snapshot,
        cancel_reason=order.cancel_reason,
        items=items,
        events=events,
        next_allowed_status=ALLOWED_TRANSITIONS.get(order.status),  # type: ignore[arg-type]
        can_cancel=order.status in CANCELLABLE_STATUSES,
        created_at=order.created_at,
        updated_at=order.updated_at,
    )


def _validate_cart_for_checkout(
    db: Session,
    user_id: str,
    profile: UserProfile,
    *,
    delivery_lat: float | None = None,
    delivery_lng: float | None = None,
):
    cart = cart_repo.get_active_cart(db, user_id)
    if cart is None or not cart.items:
        raise GuardrailViolation("EMPTY_CART", "Your cart is empty.", status_code=400)

    rest_ids = {ci.dish.restaurant_id for ci in cart.items}
    if len(rest_ids) > 1:
        raise GuardrailViolation(
            "MULTIPLE_RESTAURANTS",
            "Cart cannot contain items from multiple restaurants.",
            status_code=400,
        )

    restaurant = cart.items[0].dish.restaurant
    warnings: list[str] = []
    reasons: list[str] = []
    total_inputs: list[tuple[Decimal, int]] = []
    hash_inputs: list[tuple[str, int, Decimal]] = []
    max_prep = 0

    for ci in cart.items:
        vr = validate_dish_for_profile(
            ci.dish, profile, check_restaurant_open=True, restaurant=restaurant
        )
        reasons.extend(vr.reasons)
        warnings.extend(vr.warnings)
        total_inputs.append((ci.dish.price, ci.quantity))
        hash_inputs.append((ci.dish.id, ci.quantity, ci.dish.price))
        max_prep = max(max_prep, ci.dish.prep_minutes)

    if reasons:
        raise GuardrailViolation(
            "CHECKOUT_VALIDATION_FAILED",
            " ".join(dict.fromkeys(reasons)),
            status_code=400,
            details={"reasons": list(dict.fromkeys(reasons))},
        )

    subtotal, delivery_fee, total, within_budget, requires_high_value, total_warnings = (
        compute_totals(total_inputs, budget=profile.budget)
    )
    warnings.extend(total_warnings)

    lat = delivery_lat if delivery_lat is not None else profile.delivery_latitude
    lng = delivery_lng if delivery_lng is not None else profile.delivery_longitude
    eta = calculate_eta(
        prep_minutes=max_prep,
        restaurant_lat=restaurant.latitude,
        restaurant_lng=restaurant.longitude,
        user_lat=lat,
        user_lng=lng,
    )
    if eta.is_fallback:
        warnings.append(eta.note)

    cart_hash = compute_cart_hash(cart.id, hash_inputs)
    return (
        cart,
        restaurant,
        subtotal,
        delivery_fee,
        total,
        within_budget,
        requires_high_value,
        eta,
        cart_hash,
        list(dict.fromkeys(warnings)),
    )


def preview_order(
    db: Session,
    user_id: str,
    req: OrderPreviewRequest | None = None,
) -> OrderPreviewResponse:
    """Phase 1 of secure two-phase confirmation: validate, price, compute ETA, issue confirmation_id."""
    settings = get_settings()
    profile = _require_profile(db, user_id)
    req_data = req or OrderPreviewRequest()

    (
        cart,
        restaurant,
        subtotal,
        delivery_fee,
        total,
        within_budget,
        requires_high_value,
        eta,
        cart_hash,
        warnings,
    ) = _validate_cart_for_checkout(
        db,
        user_id,
        profile,
        delivery_lat=req_data.delivery_latitude,
        delivery_lng=req_data.delivery_longitude,
    )

    address = req_data.delivery_address or profile.delivery_address
    confirmation_id = generate_confirmation_id()
    expires_at = datetime.now(UTC) + timedelta(minutes=settings.confirmation_ttl_minutes)

    preview_items = [
        PreviewItemRead(
            dish_id=ci.dish.id,
            dish_name=ci.dish.name,
            quantity=ci.quantity,
            unit_price=float(ci.dish.price),
            line_total=float((ci.dish.price * ci.quantity).quantize(Decimal("0.01"))),
            prep_minutes=ci.dish.prep_minutes,
            veg_type=ci.dish.veg_type,
            jain_friendly=ci.dish.jain_friendly,
            allergens=list(ci.dish.allergens) if ci.dish.allergens is not None else None,
        )
        for ci in cart.items
    ]

    conf = Confirmation(
        confirmation_id=confirmation_id,
        user_id=user_id,
        cart_id=cart.id,
        cart_hash=cart_hash,
        requires_high_value_confirm=requires_high_value,
        total_snapshot=total,
        eta_minutes_snapshot=eta.estimated_delivery_minutes,
        eta_is_fallback_snapshot=eta.is_fallback,
        preview_metadata={
            "restaurant_id": restaurant.id,
            "restaurant_name": restaurant.name,
            "delivery_address": address,
        },
        expires_at=expires_at,
    )
    db.add(conf)
    db.commit()

    lines = [
        f"Order Preview from {restaurant.name} ({restaurant.id})",
        *[
            f"- {item.quantity}x {item.dish_name} @ ₹{item.unit_price:.2f} = ₹{item.line_total:.2f}"
            for item in preview_items
        ],
        f"Subtotal: ₹{subtotal:.2f} | Delivery Fee: ₹{delivery_fee:.2f} | Total: ₹{total:.2f}",
        f"Estimated Delivery: ~{eta.estimated_delivery_minutes} min ({eta.note})",
    ]
    if warnings:
        lines.append("Warnings: " + " | ".join(warnings))
    lines.append(f"Confirmation ID: {confirmation_id}")

    logger.info(
        "order_preview_created",
        user_id=user_id,
        cart_id=cart.id,
        total=float(total),
        requires_high_value=requires_high_value,
    )

    return OrderPreviewResponse(
        confirmation_id=confirmation_id,
        cart_id=cart.id,
        cart_hash=cart_hash,
        restaurant_id=restaurant.id,
        restaurant_name=restaurant.name,
        restaurant_is_open=restaurant.is_open,
        items=preview_items,
        subtotal=float(subtotal),
        delivery_fee=float(delivery_fee),
        total=float(total),
        budget=float(profile.budget) if profile.budget is not None else None,
        within_budget=within_budget,
        estimated_delivery_minutes=eta.estimated_delivery_minutes,
        max_prep_minutes=eta.max_prep_minutes,
        estimated_travel_minutes=eta.estimated_travel_minutes,
        distance_km=eta.distance_km,
        eta_is_fallback=eta.is_fallback,
        eta_note=eta.note,
        delivery_address=address,
        requires_high_value_confirm=requires_high_value,
        high_value_threshold=settings.high_value_threshold,
        warnings=warnings,
        expires_at=expires_at,
        summary_text="\n".join(lines),
    )


def place_order(db: Session, user_id: str, req: OrderPlaceRequest) -> OrderRead:
    """
    Phase 2 of secure two-phase confirmation.
    Runs atomically in a single DB transaction to prevent replay/double orders.
    """
    if not req.explicit_confirm:
        raise GuardrailViolation(
            "EXPLICIT_CONFIRM_REQUIRED",
            "Explicit user confirmation is required before placing an order.",
            status_code=400,
        )

    profile = _require_profile(db, user_id)

    try:
        conf = order_repo.get_confirmation_by_id(db, req.confirmation_id, for_update=True)
        if conf is None:
            raise GuardrailViolation(
                "CONFIRMATION_NOT_FOUND",
                "Invalid or unknown confirmation ID. Please preview your order again.",
                status_code=400,
            )
        if conf.user_id != user_id:
            raise GuardrailViolation(
                "CONFIRMATION_FORBIDDEN",
                "Confirmation ID does not belong to the authenticated user.",
                status_code=403,
            )
        if conf.used_at is not None:
            raise GuardrailViolation(
                "CONFIRMATION_ALREADY_USED",
                "This confirmation ID has already been used. Please create a new preview.",
                status_code=409,
            )
        if _ensure_aware(conf.expires_at) < datetime.now(UTC):
            raise GuardrailViolation(
                "CONFIRMATION_EXPIRED",
                "This confirmation has expired. Please preview your order again.",
                status_code=400,
            )

        (
            cart,
            restaurant,
            subtotal,
            delivery_fee,
            total,
            _within_budget,
            requires_high_value,
            eta,
            cart_hash,
            _warnings,
        ) = _validate_cart_for_checkout(db, user_id, profile)

        if conf.cart_id != cart.id:
            raise GuardrailViolation(
                "CART_MISMATCH",
                "Confirmation ID does not match the active cart.",
                status_code=400,
            )
        if conf.cart_hash != cart_hash:
            raise GuardrailViolation(
                "CART_MODIFIED",
                "Your cart has changed since the preview was generated. Please preview your order again.",
                status_code=409,
            )

        if (requires_high_value or conf.requires_high_value_confirm) and not req.high_value_confirmed:
            raise GuardrailViolation(
                "HIGH_VALUE_CONFIRM_REQUIRED",
                (
                    f"Order total ₹{total:.2f} exceeds ₹{get_settings().high_value_threshold:.0f}. "
                    "Additional explicit high-value confirmation (high_value_confirmed=true) is required."
                ),
                status_code=400,
                details={"total": float(total), "requires_high_value_confirm": True},
            )

        now = datetime.now(UTC)
        conf.used_at = now

        address = req.delivery_address or conf.preview_metadata.get("delivery_address") or profile.delivery_address
        order = Order(
            user_id=user_id,
            restaurant_id=restaurant.id,
            status="PLACED",
            subtotal=subtotal,
            delivery_fee=delivery_fee,
            total=total,
            estimated_delivery_minutes=eta.estimated_delivery_minutes,
            eta_is_fallback=eta.is_fallback,
            eta_note=eta.note,
            delivery_address_snapshot=address,
            confirmation_id=conf.confirmation_id,
        )
        db.add(order)
        db.flush()

        for ci in cart.items:
            db.add(
                OrderItem(
                    order_id=order.id,
                    dish_id=ci.dish.id,
                    dish_name_snapshot=ci.dish.name,
                    quantity=ci.quantity,
                    unit_price_snapshot=ci.dish.price,
                )
            )

        db.add(OrderEvent(order_id=order.id, status="PLACED", note="Order placed after explicit confirmation."))
        cart.status = "CHECKED_OUT"
        db.commit()

        loaded = order_repo.get_order_for_user(db, user_id, order.id)
        assert loaded is not None
        logger.info("order_placed", user_id=user_id, order_id=loaded.id, total=float(loaded.total))
        return _to_order_read(loaded)
    except GuardrailViolation:
        db.rollback()
        raise
    except Exception:
        db.rollback()
        raise


def get_order(db: Session, user_id: str, order_id: str) -> OrderRead:
    order = order_repo.get_order_for_user(db, user_id, order_id)
    if order is None:
        raise GuardrailViolation("ORDER_NOT_FOUND", "Order not found.", status_code=404)
    return _to_order_read(order)


def list_orders(db: Session, user_id: str) -> list[OrderRead]:
    return [_to_order_read(o) for o in order_repo.list_orders_for_user(db, user_id)]


def cancel_order(db: Session, user_id: str, order_id: str, reason: str | None = None) -> OrderRead:
    order = order_repo.get_order_for_user(db, user_id, order_id)
    if order is None:
        raise GuardrailViolation("ORDER_NOT_FOUND", "Order not found.", status_code=404)
    if order.status == "CANCELLED":
        raise GuardrailViolation("ALREADY_CANCELLED", "Order is already cancelled.", status_code=409)
    if order.status not in CANCELLABLE_STATUSES:
        raise GuardrailViolation(
            "CANNOT_CANCEL",
            f"Order cannot be cancelled while in status '{order.status}'.",
            status_code=409,
        )

    order.status = "CANCELLED"
    order.cancel_reason = reason or "Cancelled by customer."
    db.add(OrderEvent(order_id=order.id, status="CANCELLED", note=order.cancel_reason))
    db.commit()

    loaded = order_repo.get_order_for_user(db, user_id, order.id)
    assert loaded is not None
    logger.info("order_cancelled", user_id=user_id, order_id=loaded.id)
    return _to_order_read(loaded)


def advance_order_status(
    db: Session,
    user_id: str,
    order_id: str,
    *,
    target_status: str | None = None,
    note: str | None = None,
) -> OrderRead:
    """Controlled lifecycle simulator for valid transitions only."""
    order = order_repo.get_order_for_user(db, user_id, order_id)
    if order is None:
        raise GuardrailViolation("ORDER_NOT_FOUND", "Order not found.", status_code=404)

    next_status = ALLOWED_TRANSITIONS.get(order.status)
    if next_status is None:
        raise GuardrailViolation(
            "INVALID_TRANSITION",
            f"Order in terminal status '{order.status}' cannot transition further.",
            status_code=409,
        )
    if target_status is not None and target_status != next_status:
        raise GuardrailViolation(
            "INVALID_TRANSITION",
            f"Invalid transition from '{order.status}' to '{target_status}'. Allowed next status: '{next_status}'.",
            status_code=409,
        )

    order.status = next_status
    db.add(
        OrderEvent(
            order_id=order.id,
            status=next_status,
            note=note or f"Order status transitioned to {next_status}.",
        )
    )
    db.commit()

    loaded = order_repo.get_order_for_user(db, user_id, order.id)
    assert loaded is not None
    return _to_order_read(loaded)
