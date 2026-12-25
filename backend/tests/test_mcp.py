from __future__ import annotations

import pytest

from agent.mcp_client import call_mcp_tool
from backend.tests.conftest import issue_token
from mcp_server.server import mcp_server

EXPECTED_TOOLS = {
    "search_restaurants",
    "get_menu",
    "add_to_cart",
    "view_cart",
    "preview_order",
    "place_order",
    "track_order",
    "cancel_order",
}


@pytest.mark.asyncio
async def test_exactly_eight_mcp_tools_registered():
    tools = await mcp_server.list_tools()
    names = {t.name for t in tools}
    assert names == EXPECTED_TOOLS


def test_mcp_auth_and_end_to_end_tools(client):
    # Unauthenticated call fails safely
    bad_res, _ = call_mcp_tool("view_cart", {}, bearer_token="invalid.jwt.token", node="test")
    assert bad_res["ok"] is False
    assert bad_res["error"]["code"] == "UNAUTHORIZED"

    tok = issue_token(client, diet="veg", allergens=["peanut"], city="Bengaluru", budget=1000)

    # Search
    sr, tr = call_mcp_tool("search_restaurants", {"limit": 5}, bearer_token=tok, node="test")
    assert sr["ok"] is True
    assert tr["ok"] is True
    assert len(sr["restaurants"]) >= 1
    assert len(sr["safe_dishes"]) >= 1

    # Menu on R001 (explicitly mentioned in data/README.md)
    mr, _ = call_mcp_tool("get_menu", {"restaurant_id": "R001"}, bearer_token=tok, node="test")
    assert mr["ok"] is True
    assert mr["restaurant"]["id"] == "R001"
    safe_dish = mr["dishes"][0]["id"]

    # Add to cart
    ar, _ = call_mcp_tool("add_to_cart", {"dish_id": safe_dish, "quantity": 1}, bearer_token=tok, node="test")
    assert ar["ok"] is True
    assert ar["cart"]["item_count"] == 1

    # View cart
    vr, _ = call_mcp_tool("view_cart", {}, bearer_token=tok, node="test")
    assert vr["ok"] is True
    assert vr["cart"]["item_count"] == 1

    # Preview
    pr, _ = call_mcp_tool("preview_order", {}, bearer_token=tok, node="test")
    assert pr["ok"] is True
    conf_id = pr["preview"]["confirmation_id"]

    # Place without explicit_confirm rejected
    pf, _ = call_mcp_tool(
        "place_order",
        {"confirmation_id": conf_id, "explicit_confirm": False},
        bearer_token=tok,
        node="test",
    )
    assert pf["ok"] is False

    # Place with explicit_confirm succeeds
    po, _ = call_mcp_tool(
        "place_order",
        {"confirmation_id": conf_id, "explicit_confirm": True},
        bearer_token=tok,
        node="test",
    )
    assert po["ok"] is True
    order_id = po["order"]["id"]

    # Track
    tr_res, _ = call_mcp_tool("track_order", {"order_id": order_id}, bearer_token=tok, node="test")
    assert tr_res["ok"] is True
    assert tr_res["order"]["status"] == "PLACED"

    # Cross-user isolation on track_order & cancel_order
    tok2 = issue_token(client, diet="veg", allergens=[], city="Bengaluru")
    tr_other, _ = call_mcp_tool("track_order", {"order_id": order_id}, bearer_token=tok2, node="test")
    assert tr_other["ok"] is False

    # Cancel by owner
    cn, _ = call_mcp_tool("cancel_order", {"order_id": order_id, "reason": "test"}, bearer_token=tok, node="test")
    assert cn["ok"] is True
    assert cn["order"]["status"] == "CANCELLED"


def test_mcp_http_endpoint_requires_bearer_token(client):
    resp = client.post("/mcp/", json={"jsonrpc": "2.0", "id": 1, "method": "tools/list"})
    assert resp.status_code == 401
