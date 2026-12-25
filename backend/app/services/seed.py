from __future__ import annotations

import argparse
import csv
import json
from dataclasses import dataclass, field
from decimal import Decimal
from pathlib import Path
from typing import Any

from pydantic import BaseModel, Field, ValidationError, field_validator
from sqlalchemy.orm import Session

from backend.app.core.config import get_settings
from backend.app.core.database import get_session_factory
from backend.app.core.logging import configure_logging, get_logger
from backend.app.models.entities import Dish, Restaurant

logger = get_logger(__name__)


class RawRestaurant(BaseModel):
    id: str = Field(min_length=1, max_length=32)
    name: str = Field(min_length=1, max_length=200)
    city: str = Field(min_length=1, max_length=100)
    cuisine: str = Field(min_length=1, max_length=100)
    description: str = Field(min_length=0)
    lat: float = Field(ge=-90, le=90)
    lng: float = Field(ge=-180, le=180)
    rating: float = Field(ge=0, le=5)
    open_hours: str = Field(min_length=1, max_length=50)
    is_open: bool
    price_band: int = Field(ge=1, le=4)


class RawDish(BaseModel):
    id: str = Field(min_length=1, max_length=32)
    restaurant_id: str = Field(min_length=1, max_length=32)
    name: str = Field(min_length=1, max_length=200)
    veg_type: str
    jain_friendly: bool
    spice_level: int = Field(ge=0, le=5)
    allergens: list[str] | None = None
    price: Decimal = Field(ge=0)
    prep_minutes: int = Field(ge=0)
    rating: float = Field(ge=0, le=5)

    @field_validator("veg_type")
    @classmethod
    def _validate_veg_type(cls, v: str) -> str:
        norm = v.strip().lower()
        if norm not in {"veg", "egg", "nonveg"}:
            raise ValueError(f"Invalid veg_type: {v!r}")
        return norm

    @field_validator("allergens", mode="before")
    @classmethod
    def _parse_allergens(cls, v: Any) -> list[str] | None:
        if v is None:
            return None
        if isinstance(v, list):
            return [str(item).strip().lower() for item in v if str(item).strip()]
        if isinstance(v, str):
            raw = v.strip()
            if not raw:
                return []
            if raw.startswith("["):
                parsed = json.loads(raw)
                if isinstance(parsed, list):
                    return [str(item).strip().lower() for item in parsed if str(item).strip()]
            return [part.strip().lower() for part in raw.split(";") if part.strip()]
        raise ValueError(f"Invalid allergens format: {type(v).__name__}")


@dataclass
class ImportReport:
    restaurants_imported: int = 0
    restaurants_skipped: int = 0
    restaurants_invalid: int = 0
    dishes_imported: int = 0
    dishes_skipped: int = 0
    dishes_invalid: int = 0
    errors: list[str] = field(default_factory=list)

    def as_dict(self) -> dict[str, Any]:
        return {
            "restaurants": {
                "imported": self.restaurants_imported,
                "skipped": self.restaurants_skipped,
                "invalid": self.restaurants_invalid,
            },
            "dishes": {
                "imported": self.dishes_imported,
                "skipped": self.dishes_skipped,
                "invalid": self.dishes_invalid,
            },
            "errors": self.errors,
        }


def _load_records(data_dir: Path, base_name: str) -> list[dict[str, Any]]:
    json_path = data_dir / f"{base_name}.json"
    csv_path = data_dir / f"{base_name}.csv"
    if json_path.exists():
        raw = json.loads(json_path.read_text(encoding="utf-8"))
        if not isinstance(raw, list):
            raise ValueError(f"{json_path} must contain a JSON array.")
        return raw
    if csv_path.exists():
        with csv_path.open("r", encoding="utf-8", newline="") as f:
            reader = csv.DictReader(f)
            return list(reader)
    raise FileNotFoundError(f"Could not find {json_path} or {csv_path}")


def seed_database(
    db: Session,
    data_dir: Path | str | None = None,
    *,
    restaurants_records: list[dict[str, Any]] | None = None,
    dishes_records: list[dict[str, Any]] | None = None,
) -> ImportReport:
    """
    Validate and idempotently seed restaurants and dishes.
    - Preserves original IDs exactly (R001..R120, D0001..D3000).
    - Never fabricates missing fields.
    - Reports imported, skipped, and invalid records.
    """
    report = ImportReport()
    base_dir = Path(data_dir or get_settings().data_dir)

    raw_restaurants = (
        restaurants_records
        if restaurants_records is not None
        else _load_records(base_dir, "restaurants")
    )
    raw_dishes = (
        dishes_records
        if dishes_records is not None
        else _load_records(base_dir, "dishes")
    )

    existing_rest_ids = {row[0] for row in db.query(Restaurant.id).all()}
    seen_rest_ids = set(existing_rest_ids)
    new_restaurants: list[Restaurant] = []

    for idx, item in enumerate(raw_restaurants):
        try:
            rec = RawRestaurant.model_validate(item)
        except ValidationError as exc:
            report.restaurants_invalid += 1
            report.errors.append(f"restaurant[{idx}]: {exc.errors()[0]['msg']}")
            continue

        if rec.id in seen_rest_ids:
            report.restaurants_skipped += 1
            continue

        seen_rest_ids.add(rec.id)
        new_restaurants.append(
            Restaurant(
                id=rec.id,
                name=rec.name,
                city=rec.city,
                cuisine=rec.cuisine,
                description=rec.description,
                latitude=rec.lat,
                longitude=rec.lng,
                rating=rec.rating,
                open_hours=rec.open_hours,
                is_open=rec.is_open,
                price_band=rec.price_band,
            )
        )
        report.restaurants_imported += 1

    if new_restaurants:
        db.add_all(new_restaurants)
        db.flush()

    existing_dish_ids = {row[0] for row in db.query(Dish.id).all()}
    seen_dish_ids = set(existing_dish_ids)
    new_dishes: list[Dish] = []

    for idx, item in enumerate(raw_dishes):
        try:
            rec = RawDish.model_validate(item)
        except ValidationError as exc:
            report.dishes_invalid += 1
            report.errors.append(f"dish[{idx}]: {exc.errors()[0]['msg']}")
            continue

        if rec.restaurant_id not in seen_rest_ids:
            report.dishes_invalid += 1
            report.errors.append(
                f"dish[{idx}] ({rec.id}): unknown restaurant_id '{rec.restaurant_id}'"
            )
            continue

        if rec.id in seen_dish_ids:
            report.dishes_skipped += 1
            continue

        seen_dish_ids.add(rec.id)
        new_dishes.append(
            Dish(
                id=rec.id,
                restaurant_id=rec.restaurant_id,
                name=rec.name,
                veg_type=rec.veg_type,
                jain_friendly=rec.jain_friendly,
                spice_level=rec.spice_level,
                allergens=rec.allergens,
                price=rec.price.quantize(Decimal("0.01")),
                prep_minutes=rec.prep_minutes,
                rating=rec.rating,
            )
        )
        report.dishes_imported += 1

    if new_dishes:
        db.add_all(new_dishes)

    db.commit()
    logger.info("dataset_seed_completed", **report.as_dict())
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description="Seed Twiggy Genie dataset into database.")
    parser.add_argument("--data-dir", default=None, help="Directory containing dataset files.")
    args = parser.parse_args()

    configure_logging()
    session = get_session_factory()()
    try:
        report = seed_database(session, data_dir=args.data_dir)
        print(json.dumps(report.as_dict(), indent=2))
    finally:
        session.close()


if __name__ == "__main__":
    main()
