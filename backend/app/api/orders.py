from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy.orm import Session

from agent.runner import sync_session_after_external_order
from backend.app.api.deps import get_current_user
from backend.app.core.database import get_db
from backend.app.models.entities import User
from backend.app.schemas.order import (
    OrderCancelRequest,
    OrderPlaceRequest,
    OrderPreviewRequest,
    OrderPreviewResponse,
    OrderRead,
    OrderStatus,
)
from backend.app.services import order_service
from backend.app.services.guardrails import GuardrailViolation

router = APIRouter(prefix="/api/orders", tags=["Orders"])


class AdvanceOrderRequest(BaseModel):
    target_status: OrderStatus | None = None
    note: str | None = None


def _raise_violation(exc: GuardrailViolation) -> None:
    raise HTTPException(
        status_code=exc.status_code,
        detail={"code": exc.code, "message": exc.message, "details": exc.details},
    ) from exc


@router.get("", response_model=list[OrderRead])
def list_orders(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[OrderRead]:
    return order_service.list_orders(db, user.id)


@router.post("/preview", response_model=OrderPreviewResponse)
def preview_order(
    req: OrderPreviewRequest | None = None,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> OrderPreviewResponse:
    try:
        return order_service.preview_order(db, user.id, req)
    except GuardrailViolation as exc:
        _raise_violation(exc)
        raise


@router.post("/place", response_model=OrderRead, status_code=status.HTTP_201_CREATED)
def place_order(
    req: OrderPlaceRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> OrderRead:
    try:
        order = order_service.place_order(db, user.id, req)
        sync_session_after_external_order(user.id, order.model_dump(mode="json"))
        return order
    except GuardrailViolation as exc:
        _raise_violation(exc)
        raise


@router.get("/{order_id}", response_model=OrderRead)
def get_order(
    order_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> OrderRead:
    try:
        return order_service.get_order(db, user.id, order_id)
    except GuardrailViolation as exc:
        _raise_violation(exc)
        raise


@router.post("/{order_id}/cancel", response_model=OrderRead)
def cancel_order(
    order_id: str,
    req: OrderCancelRequest | None = None,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> OrderRead:
    try:
        return order_service.cancel_order(db, user.id, order_id, reason=req.reason if req else None)
    except GuardrailViolation as exc:
        _raise_violation(exc)
        raise


@router.post("/{order_id}/advance", response_model=OrderRead)
def advance_order(
    order_id: str,
    req: AdvanceOrderRequest | None = None,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> OrderRead:
    """Controlled order simulator endpoint: advances valid lifecycle transitions only."""
    try:
        return order_service.advance_order_status(
            db,
            user.id,
            order_id,
            target_status=req.target_status if req else None,
            note=req.note if req else None,
        )
    except GuardrailViolation as exc:
        _raise_violation(exc)
        raise
