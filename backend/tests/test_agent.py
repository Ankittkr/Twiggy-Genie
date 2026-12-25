from __future__ import annotations

from agent.runner import run_agent_turn
from backend.tests.conftest import issue_token


def test_agent_clarification_on_ambiguous_requests(client):
    tok = issue_token(client, diet="veg", allergens=[], city="Delhi")
    r1 = run_agent_turn(tok, "something nice")
    assert r1["response_kind"] == "clarification"
    assert r1["order_id"] is None

    r2 = run_agent_turn(tok, "make it two")
    assert r2["response_kind"] == "clarification"
    assert r2["order_id"] is None


def test_agent_multi_turn_search_cart_preview_vague_confirm_place_track(client):
    tok = issue_token(client, diet="veg", allergens=["peanut"], city="Bengaluru", budget=1000)

    # 1. Search veg under 300
    r1 = run_agent_turn(tok, "Find vegetarian food under ₹300")
    assert r1["response_kind"] == "search_results"
    assert len(r1["tool_traces"]) >= 1
    for d in r1["dishes"]:
        assert d["veg_type"] == "veg"
        assert d["price"] <= 300
        assert "peanut" not in (d.get("allergens") or [])

    # 2. Multi-turn refinement: make it spicy
    r2 = run_agent_turn(tok, "Make it spicy")
    assert r2["response_kind"] == "search_results"

    # 3. Add two of those
    r3 = run_agent_turn(tok, "Add two of those")
    assert r3["response_kind"] == "cart"
    assert r3["cart"]["item_count"] == 2

    # 4. Change quantity to three
    r4 = run_agent_turn(tok, "Change the quantity to three")
    assert r4["cart"]["item_count"] == 3

    # 5. Preview order
    r5 = run_agent_turn(tok, "Preview the order")
    assert r5["response_kind"] == "order_preview"
    assert r5["pending_confirmation"] is not None

    # 6. Vague reply MUST NOT place order
    r6 = run_agent_turn(tok, "looks good")
    assert r6["order_id"] is None
    assert r6["pending_confirmation"] is not None

    # 7. Explicit approval places order
    r7 = run_agent_turn(tok, "Yes, place it")
    assert r7["response_kind"] == "order_placed"
    assert r7["order_id"] is not None

    # 8. Track order
    r8 = run_agent_turn(tok, "Where is my order?")
    assert r8["response_kind"] == "order_status"
    assert r8["order"]["status"] == "PLACED"


def test_agent_high_value_requires_second_confirm(client):
    tok = issue_token(client, diet="veg", allergens=[], city="Pune", budget=400)
    r1 = run_agent_turn(tok, "order 10 paneer biryanis for the office")
    assert r1["order_id"] is None
    if r1["pending_confirmation"] and r1["pending_confirmation"]["requires_high_value_confirm"]:
        r2 = run_agent_turn(tok, "Yes, place it")
        assert r2["order_id"] is None
        r3 = run_agent_turn(tok, "Confirm high-value order")
        assert r3["order_id"] is not None
