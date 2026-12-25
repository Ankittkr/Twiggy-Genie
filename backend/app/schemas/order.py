from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

OrderStatus = Literal[
    "PLACED",
    "ACCEPTED",
    "PREPARING",
    "OUT_FOR_DELIVERY",
    "DELIVERED",
    "CANCELLED",
]


class OrderPreviewRequest(BaseModel):
    delivery_latitude: float | None = Field(default=None, ge=-90, le=90)
    delivery_longitude: float | None = Field(default=None, ge=-180, le=180)
    delivery_address: str | None = Field(default=None, max_length=500)


class PreviewItemRead(BaseModel):
    dish_id: str
    dish_name: str
    quantity: int
    unit_price: float
    line_total: float
    prep_minutes: int
    veg_type: str
    jain_friendly: bool
    allergens: list[str] | None


class OrderPreviewResponse(BaseModel):
    confirmation_id: str
    cart_id: str
    cart_hash: str
    restaurant_id: str
    restaurant_name: str
    restaurant_is_open: bool
    items: list[PreviewItemRead]
    subtotal: float
    delivery_fee: float
    total: float
    budget: float | None = None
    within_budget: bool | None = None
    estimated_delivery_minutes: int
    max_prep_minutes: int
    estimated_travel_minutes: int
    distance_km: float | None = None
    eta_is_fallback: bool
    eta_note: str
    delivery_address: str | None = None
    requires_high_value_confirm: bool
    high_value_threshold: float
    warnings: list[str] = Field(default_factory=list)
    expires_at: datetime
    summary_text: str


class OrderPlaceRequest(BaseModel):
    confirmation_id: str = Field(min_length=8, max_length=128)
    explicit_confirm: bool = Field(
        default=False,
        description="Must be True to confirm order placement after reviewing preview.",
    )
    high_value_confirmed: bool = Field(
        default=False,
        description="Must be True when order total exceeds ₹2,000.",
    )
    delivery_address: str | None = Field(default=None, max_length=500)


class OrderCancelRequest(BaseModel):
    reason: str | None = Field(default=None, max_length=255)


class OrderItemRead(BaseModel):
    id: str
    dish_id: str
    dish_name: str
    quantity: int
    unit_price: float
    line_total: float


class OrderEventRead(BaseModel):
    status: OrderStatus
    note: str | None = None
    created_at: datetime


class OrderRead(BaseModel):
    id: str
    restaurant_id: str
    restaurant_name: str
    status: OrderStatus
    subtotal: float
    delivery_fee: float
    total: float
    estimated_delivery_minutes: int
    eta_is_fallback: bool
    eta_note: str | None = None
    delivery_address: str | None = None
    cancel_reason: str | None = None
    items: list[OrderItemRead] = Field(default_factory=list)
    events: list[OrderEventRead] = Field(default_factory=list)
    next_allowed_status: OrderStatus | None = None
    can_cancel: bool = False
    created_at: datetime
    updated_at: datetime
