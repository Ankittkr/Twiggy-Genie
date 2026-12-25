from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from agent.runner import sync_session_after_external_cart_change
from backend.app.api.deps import get_current_user
from backend.app.core.database import get_db
from backend.app.models.entities import User
from backend.app.schemas.cart import CartItemCreate, CartItemUpdate, CartRead
from backend.app.services import cart_service
from backend.app.services.guardrails import GuardrailViolation

router = APIRouter(prefix="/api/cart", tags=["Cart"])


def _raise_violation(exc: GuardrailViolation) -> None:
    raise HTTPException(
        status_code=exc.status_code,
        detail={"code": exc.code, "message": exc.message, "details": exc.details},
    ) from exc


@router.get("", response_model=CartRead)
def view_cart(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> CartRead:
    try:
        return cart_service.get_cart(db, user.id)
    except GuardrailViolation as exc:
        _raise_violation(exc)
        raise


@router.post("/items", response_model=CartRead, status_code=status.HTTP_201_CREATED)
def add_cart_item(
    req: CartItemCreate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> CartRead:
    try:
        cart = cart_service.add_item_to_cart(db, user.id, req.dish_id, req.quantity)
        sync_session_after_external_cart_change(user.id)
        return cart
    except GuardrailViolation as exc:
        _raise_violation(exc)
        raise


@router.patch("/items/{item_id}", response_model=CartRead)
def update_cart_item(
    item_id: str,
    req: CartItemUpdate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> CartRead:
    try:
        cart = cart_service.update_cart_item(db, user.id, item_id, req.quantity)
        sync_session_after_external_cart_change(user.id)
        return cart
    except GuardrailViolation as exc:
        _raise_violation(exc)
        raise


@router.delete("/items/{item_id}", response_model=CartRead)
def delete_cart_item(
    item_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> CartRead:
    try:
        cart = cart_service.remove_cart_item(db, user.id, item_id)
        sync_session_after_external_cart_change(user.id)
        return cart
    except GuardrailViolation as exc:
        _raise_violation(exc)
        raise
