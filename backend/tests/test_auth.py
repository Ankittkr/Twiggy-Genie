from __future__ import annotations

from datetime import UTC, datetime, timedelta

import jwt

from backend.app.core.config import get_settings
from backend.tests.conftest import issue_token


def test_valid_token_and_profile(client):
    token = issue_token(client, diet="jain", allergens=["gluten"], city="Mumbai", budget=750)
    resp = client.get("/api/profile", headers={"Authorization": f"Bearer {token}"})
    assert resp.status_code == 200
    data = resp.json()
    assert data["diet"] == "jain"
    assert data["allergens"] == ["gluten"]
    assert data["city"] == "Mumbai"
    assert data["budget"] == 750.0


def test_invalid_and_missing_token_rejected(client):
    assert client.get("/api/profile").status_code == 401
    assert client.get("/api/cart").status_code == 401
    resp = client.get("/api/profile", headers={"Authorization": "Bearer not-a-valid-jwt"})
    assert resp.status_code == 401


def test_expired_token_rejected(client):
    settings = get_settings()
    now = datetime.now(UTC)
    expired = jwt.encode(
        {
            "sub": "usr_expired",
            "iat": int((now - timedelta(hours=2)).timestamp()),
            "exp": int((now - timedelta(hours=1)).timestamp()),
            "typ": "access",
        },
        settings.jwt_secret_key,
        algorithm=settings.jwt_algorithm,
    )
    resp = client.get("/api/profile", headers={"Authorization": f"Bearer {expired}"})
    assert resp.status_code == 401
    assert "expired" in resp.json()["detail"].lower()


def test_user_isolation_profile_and_cart(client, db_session):
    tok1 = issue_token(client, diet="veg", allergens=[], city="Bengaluru")
    tok2 = issue_token(client, diet="veg", allergens=[], city="Bengaluru")

    add_resp = client.post(
        "/api/cart/items",
        json={"dish_id": "D0001", "quantity": 1},
        headers={"Authorization": f"Bearer {tok1}"},
    )
    assert add_resp.status_code == 201
    item_id = add_resp.json()["items"][0]["id"]

    # User 2 cart is empty
    c2 = client.get("/api/cart", headers={"Authorization": f"Bearer {tok2}"})
    assert c2.status_code == 200
    assert c2.json()["items"] == []

    # User 2 cannot modify or delete user 1's cart item
    assert (
        client.patch(
            f"/api/cart/items/{item_id}",
            json={"quantity": 5},
            headers={"Authorization": f"Bearer {tok2}"},
        ).status_code
        == 404
    )
    assert (
        client.delete(
            f"/api/cart/items/{item_id}",
            headers={"Authorization": f"Bearer {tok2}"},
        ).status_code
        == 404
    )
