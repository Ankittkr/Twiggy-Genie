from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field, field_validator

DietType = Literal["veg", "jain", "eggetarian", "nonveg"]


def normalize_allergens(values: list[str] | None) -> list[str]:
    if not values:
        return []
    cleaned: list[str] = []
    seen: set[str] = set()
    for item in values:
        norm = item.strip().lower()
        if norm and norm not in seen:
            seen.add(norm)
            cleaned.append(norm)
    return cleaned


class EvalTokenRequest(BaseModel):
    diet: DietType = "veg"
    allergens: list[str] = Field(default_factory=list)
    city: str = Field(min_length=1, max_length=100)
    budget: float | None = Field(default=None, ge=0)
    delivery_latitude: float | None = Field(default=None, ge=-90, le=90)
    delivery_longitude: float | None = Field(default=None, ge=-180, le=180)
    delivery_address: str | None = Field(default=None, max_length=500)

    @field_validator("allergens")
    @classmethod
    def _clean_allergens(cls, v: list[str]) -> list[str]:
        return normalize_allergens(v)

    @field_validator("city")
    @classmethod
    def _clean_city(cls, v: str) -> str:
        s = v.strip()
        if not s:
            raise ValueError("city cannot be empty")
        return s


class EvalTokenResponse(BaseModel):
    token: str
    token_type: str = "bearer"
    expires_at: datetime


class ProfileRead(BaseModel):
    user_id: str
    diet: DietType
    allergens: list[str]
    city: str
    budget: float | None = None
    delivery_latitude: float | None = None
    delivery_longitude: float | None = None
    delivery_address: str | None = None
    created_at: datetime
    updated_at: datetime


class ProfileUpdate(BaseModel):
    diet: DietType | None = None
    allergens: list[str] | None = None
    city: str | None = Field(default=None, min_length=1, max_length=100)
    budget: float | None = Field(default=None, ge=0)
    delivery_latitude: float | None = Field(default=None, ge=-90, le=90)
    delivery_longitude: float | None = Field(default=None, ge=-180, le=180)
    delivery_address: str | None = Field(default=None, max_length=500)

    @field_validator("allergens")
    @classmethod
    def _clean_allergens(cls, v: list[str] | None) -> list[str] | None:
        if v is None:
            return None
        return normalize_allergens(v)
