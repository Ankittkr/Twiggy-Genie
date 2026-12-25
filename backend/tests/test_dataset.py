from __future__ import annotations

from pathlib import Path

from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from backend.app.core.database import Base
from backend.app.models.entities import Dish, Restaurant
from backend.app.services.seed import seed_database

DATA_DIR = Path(__file__).resolve().parents[2] / "data"


def test_dataset_counts_ids_and_relationships(db_session):
    rest_count = db_session.execute(select(func.count(Restaurant.id))).scalar_one()
    dish_count = db_session.execute(select(func.count(Dish.id))).scalar_one()
    assert rest_count == 120
    assert dish_count == 3000

    r001 = db_session.get(Restaurant, "R001")
    r120 = db_session.get(Restaurant, "R120")
    d0001 = db_session.get(Dish, "D0001")
    d3000 = db_session.get(Dish, "D3000")
    assert r001 is not None and r001.id == "R001"
    assert r120 is not None and r120.id == "R120"
    assert d0001 is not None and d0001.restaurant_id == "R001"
    assert d3000 is not None and d3000.restaurant_id == "R120"

    # All 6 cities represented
    cities = set(db_session.execute(select(Restaurant.city).distinct()).scalars().all())
    assert cities == {"Bengaluru", "Mumbai", "Delhi", "Hyderabad", "Chennai", "Pune"}

    # No orphan dishes
    orphans = db_session.execute(
        select(func.count(Dish.id)).where(~Dish.restaurant_id.in_(select(Restaurant.id)))
    ).scalar_one()
    assert orphans == 0


def test_seed_is_idempotent(db_session):
    report = seed_database(db_session, data_dir=DATA_DIR)
    assert report.restaurants_imported == 0
    assert report.restaurants_skipped == 120
    assert report.dishes_imported == 0
    assert report.dishes_skipped == 3000
    assert report.restaurants_invalid == 0
    assert report.dishes_invalid == 0


def test_seed_rejects_malformed_and_orphan_records():
    eng = create_engine("sqlite:///:memory:", poolclass=StaticPool, future=True)
    Base.metadata.create_all(bind=eng)
    Local = sessionmaker(bind=eng, future=True)
    with Local() as s:
        report = seed_database(
            s,
            restaurants_records=[
                {
                    "id": "R999",
                    "name": "Good Place",
                    "city": "Bengaluru",
                    "cuisine": "South Indian",
                    "description": "Fresh food",
                    "lat": 12.97,
                    "lng": 77.59,
                    "rating": 4.2,
                    "open_hours": "09:00-22:00",
                    "is_open": True,
                    "price_band": 2,
                },
                {
                    "id": "BAD",
                    "name": "Invalid Rating",
                    "city": "Bengaluru",
                    "cuisine": "South Indian",
                    "description": "bad",
                    "lat": 12.97,
                    "lng": 77.59,
                    "rating": 9.9,  # invalid
                    "open_hours": "09:00-22:00",
                    "is_open": True,
                    "price_band": 2,
                },
            ],
            dishes_records=[
                {
                    "id": "D9991",
                    "restaurant_id": "R999",
                    "name": "Valid Dosa",
                    "veg_type": "veg",
                    "jain_friendly": True,
                    "spice_level": 2,
                    "allergens": "peanut;dairy",
                    "price": 120,
                    "prep_minutes": 10,
                    "rating": 4.5,
                },
                {
                    "id": "D9992",
                    "restaurant_id": "R_MISSING",  # orphan
                    "name": "Orphan Dish",
                    "veg_type": "veg",
                    "jain_friendly": False,
                    "spice_level": 1,
                    "allergens": [],
                    "price": 100,
                    "prep_minutes": 10,
                    "rating": 4.0,
                },
                {
                    "id": "D9993",
                    "restaurant_id": "R999",
                    "name": "Bad Veg Type",
                    "veg_type": "meat",  # invalid
                    "jain_friendly": False,
                    "spice_level": 1,
                    "allergens": [],
                    "price": 100,
                    "prep_minutes": 10,
                    "rating": 4.0,
                },
            ],
        )
        assert report.restaurants_imported == 1
        assert report.restaurants_invalid == 1
        assert report.dishes_imported == 1
        assert report.dishes_invalid == 2
        d = s.get(Dish, "D9991")
        assert d is not None and d.allergens == ["peanut", "dairy"]
    eng.dispose()
