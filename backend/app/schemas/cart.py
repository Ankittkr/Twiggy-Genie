from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field


class CartItemCreate(BaseModel):
    dish_id: str = Field(min_length=1, max_length=32)
    quantity: int = Field(default=1, ge=1, le=50)


class CartItemUpdate(BaseModel):
    quantity: int = Field(ge=0, le=50, description="Set to 0 to remove the item.")


class CartItemRead(BaseModel):
    id: str
    dish_id: str
    dish_name: str
    restaurant_id: str
    restaurant_name: str
    veg_type: str
    jain_friendly: bool
    spice_level: int
    allergens: list[str] | None
    quantity: int
    unit_price: float
    line_total: float
    prep_minutes: int
    created_at: datetime


class CartRead(BaseModel):
    cart_id: str
    status: str
    restaurant_id: str | None = None
    restaurant_name: str | None = None
    restaurant_is_open: bool | None = None
    items: list[CartItemRead] = Field(default_factory=list)
    item_count: int = 0
    subtotal: float = 0.0
    delivery_fee: float = 0.0
    total: float = 0.0
    budget: float | None = None
    within_budget: bool | None = None
    requires_high_value_confirm: bool = False
    cart_hash: str
    warnings: list[str] = Field(default_factory=list)
    updated_at: datetime
