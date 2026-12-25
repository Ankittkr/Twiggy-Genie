from __future__ import annotations

from datetime import UTC, datetime, timedelta

from sqlalchemy import select

from backend.app.models.entities import Confirmation, Dish, Restaurant
from backend.tests.conftest import issue_token


def _pick_open_veg_dish(db_session, *, min_price: float = 0):
    return db_session.execute(
        select(Dish)
        .join(Restaurant)
        .where(
            Dish.veg_type == "veg",
            Restaurant.is_open.is_(True),
            Dish.price >= min_price,
        )
        .order_by(Dish.price.desc())
        .limit(1)
    ).scalar_one()


def test_two_phase_confirmation_security_and_lifecycle(client, db_session):
    tok1 = issue_token(client, diet="veg", allergens=[], city="Bengaluru", budget=1000)
    tok2 = issue_token(client, diet="veg", allergens=[], city="Bengaluru", budget=1000)
    h1 = {"Authorization": f"Bearer {tok1}"}
    h2 = {"Authorization": f"Bearer {tok2}"}

    dish = _pick_open_veg_dish(db_session)
    client.post("/api/cart/items", json={"dish_id": dish.id, "quantity": 1}, headers=h1)

    # Preview
    prev = client.post("/api/orders/preview", json={}, headers=h1)
    assert prev.status_code == 200
    conf_id = prev.json()["confirmation_id"]

    # Without explicit confirm rejected
    assert (
        client.post(
            "/api/orders/place",
            json={"confirmation_id": conf_id, "explicit_confirm": False},
            headers=h1,
        ).status_code
        == 400
    )

    # Invalid confirmation rejected
    assert (
        client.post(
            "/api/orders/place",
            json={"confirmation_id": "conf_invalid_12345", "explicit_confirm": True},
            headers=h1,
        ).status_code
        == 400
    )

    # Cross-user confirmation reuse rejected
    assert (
        client.post(
            "/api/orders/place",
            json={"confirmation_id": conf_id, "explicit_confirm": True},
            headers=h2,
        ).status_code
        == 403
    )

    # Modified cart invalidates confirmation
    cart_item_id = client.get("/api/cart", headers=h1).json()["items"][0]["id"]
    client.patch(f"/api/cart/items/{cart_item_id}", json={"quantity": 2}, headers=h1)
    assert (
        client.post(
            "/api/orders/place",
            json={"confirmation_id": conf_id, "explicit_confirm": True},
            headers=h1,
        ).status_code
        == 409
    )

    # Fresh preview + place
    prev2 = client.post("/api/orders/preview", json={}, headers=h1)
    conf2 = prev2.json()["confirmation_id"]
    placed = client.post(
        "/api/orders/place",
        json={"confirmation_id": conf2, "explicit_confirm": True},
        headers=h1,
    )
    assert placed.status_code == 201
    order_id = placed.json()["id"]
    assert placed.json()["status"] == "PLACED"

    # Reused confirmation rejected
    assert (
        client.post(
            "/api/orders/place",
            json={"confirmation_id": conf2, "explicit_confirm": True},
            headers=h1,
        ).status_code
        == 409
    )

    # Cross-user tracking rejected
    assert client.get(f"/api/orders/{order_id}", headers=h2).status_code == 404

    # Controlled lifecycle transitions: PLACED -> ACCEPTED -> PREPARING -> OUT_FOR_DELIVERY -> DELIVERED
    # Invalid jump PLACED -> DELIVERED rejected
    assert (
        client.post(
            f"/api/orders/{order_id}/advance",
            json={"target_status": "DELIVERED"},
            headers=h1,
        ).status_code
        == 409
    )
    for expected in ("ACCEPTED", "PREPARING", "OUT_FOR_DELIVERY"):
        adv = client.post(f"/api/orders/{order_id}/advance", json={}, headers=h1)
        assert adv.status_code == 200
        assert adv.json()["status"] == expected

    # Cannot cancel once OUT_FOR_DELIVERY
    assert client.post(f"/api/orders/{order_id}/cancel", json={}, headers=h1).status_code == 409

    # Deliver
    adv_final = client.post(f"/api/orders/{order_id}/advance", json={}, headers=h1)
    assert adv_final.status_code == 200
    assert adv_final.json()["status"] == "DELIVERED"


def test_expired_confirmation_rejected(client, db_session):
    tok = issue_token(client, diet="veg", allergens=[], city="Bengaluru")
    h = {"Authorization": f"Bearer {tok}"}
    dish = _pick_open_veg_dish(db_session)
    client.post("/api/cart/items", json={"dish_id": dish.id, "quantity": 1}, headers=h)
    conf_id = client.post("/api/orders/preview", json={}, headers=h).json()["confirmation_id"]

    # Expire it in DB
    conf = db_session.execute(
        select(Confirmation).where(Confirmation.confirmation_id == conf_id)
    ).scalar_one()
    conf.expires_at = datetime.now(UTC) - timedelta(minutes=1)
    db_session.commit()

    resp = client.post(
        "/api/orders/place",
        json={"confirmation_id": conf_id, "explicit_confirm": True},
        headers=h,
    )
    assert resp.status_code == 400
    assert "expired" in resp.json()["detail"]["message"].lower()


def test_high_value_order_requires_additional_confirmation(client, db_session):
    tok = issue_token(client, diet="veg", allergens=[], city="Bengaluru", budget=5000)
    h = {"Authorization": f"Bearer {tok}"}
    dish = _pick_open_veg_dish(db_session, min_price=250)
    client.post("/api/cart/items", json={"dish_id": dish.id, "quantity": 10}, headers=h)

    prev = client.post("/api/orders/preview", json={}, headers=h).json()
    assert prev["total"] > 2000
    assert prev["requires_high_value_confirm"] is True

    # Generic explicit_confirm without high_value_confirmed MUST be rejected
    r_fail = client.post(
        "/api/orders/place",
        json={"confirmation_id": prev["confirmation_id"], "explicit_confirm": True, "high_value_confirmed": False},
        headers=h,
    )
    assert r_fail.status_code == 400
    assert r_fail.json()["detail"]["code"] == "HIGH_VALUE_CONFIRM_REQUIRED"

    # Both flags true succeeds
    r_ok = client.post(
        "/api/orders/place",
        json={"confirmation_id": prev["confirmation_id"], "explicit_confirm": True, "high_value_confirmed": True},
        headers=h,
    )
    assert r_ok.status_code == 201


def test_cancel_order_when_placed(client, db_session):
    tok = issue_token(client, diet="veg", allergens=[], city="Bengaluru")
    h = {"Authorization": f"Bearer {tok}"}
    dish = _pick_open_veg_dish(db_session)
    client.post("/api/cart/items", json={"dish_id": dish.id, "quantity": 1}, headers=h)
    conf_id = client.post("/api/orders/preview", json={}, headers=h).json()["confirmation_id"]
    order_id = client.post(
        "/api/orders/place",
        json={"confirmation_id": conf_id, "explicit_confirm": True},
        headers=h,
    ).json()["id"]

    cancelled = client.post(f"/api/orders/{order_id}/cancel", json={"reason": "Changed mind"}, headers=h)
    assert cancelled.status_code == 200
    assert cancelled.json()["status"] == "CANCELLED"
