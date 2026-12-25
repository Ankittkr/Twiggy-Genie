from __future__ import annotations

from sqlalchemy import select

from backend.app.models.entities import Dish, Restaurant
from backend.tests.conftest import issue_token


def test_cart_add_update_remove_and_invalid_dish(client, db_session):
    tok = issue_token(client, diet="veg", allergens=["peanut"], city="Bengaluru")
    h = {"Authorization": f"Bearer {tok}"}

    # Find a safe veg peanut-free open dish
    dish = next(
        d
        for d in db_session.execute(
            select(Dish).join(Restaurant).where(Dish.veg_type == "veg", Restaurant.is_open.is_(True)).limit(100)
        )
        .scalars()
        .all()
        if "peanut" not in (d.allergens or [])
    )

    # Add
    r = client.post("/api/cart/items", json={"dish_id": dish.id, "quantity": 2}, headers=h)
    assert r.status_code == 201
    cart = r.json()
    assert cart["item_count"] == 2
    assert cart["subtotal"] == round(float(dish.price) * 2, 2)
    item_id = cart["items"][0]["id"]

    # Update qty
    r2 = client.patch(f"/api/cart/items/{item_id}", json={"quantity": 3}, headers=h)
    assert r2.status_code == 200
    assert r2.json()["item_count"] == 3

    # Remove
    r3 = client.delete(f"/api/cart/items/{item_id}", headers=h)
    assert r3.status_code == 200
    assert r3.json()["items"] == []

    # Invalid dish
    assert client.post("/api/cart/items", json={"dish_id": "D99999", "quantity": 1}, headers=h).status_code == 404


def test_cart_rejects_nonveg_and_allergen_and_closed(client, db_session):
    tok = issue_token(client, diet="veg", allergens=["peanut"], city="Bengaluru")
    h = {"Authorization": f"Bearer {tok}"}

    nonveg = db_session.execute(
        select(Dish).join(Restaurant).where(Dish.veg_type == "nonveg", Restaurant.is_open.is_(True)).limit(1)
    ).scalar_one()
    assert client.post("/api/cart/items", json={"dish_id": nonveg.id, "quantity": 1}, headers=h).status_code == 400

    peanut = next(
        d
        for d in db_session.execute(
            select(Dish).join(Restaurant).where(Dish.veg_type == "veg", Restaurant.is_open.is_(True)).limit(200)
        )
        .scalars()
        .all()
        if "peanut" in (d.allergens or [])
    )
    assert client.post("/api/cart/items", json={"dish_id": peanut.id, "quantity": 1}, headers=h).status_code == 400

    closed = db_session.execute(
        select(Dish).join(Restaurant).where(Dish.veg_type == "veg", Restaurant.is_open.is_(False)).limit(1)
    ).scalar_one()
    if "peanut" not in (closed.allergens or []):
        assert client.post("/api/cart/items", json={"dish_id": closed.id, "quantity": 1}, headers=h).status_code == 400
