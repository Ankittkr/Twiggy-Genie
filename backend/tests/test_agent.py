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


def test_agent_add_named_dish_to_cart(client):
    tok = issue_token(client, diet="veg", allergens=[], city="Delhi", budget=1000)
    res = run_agent_turn(tok, "add chole bhature to the cart")
    assert res["response_kind"] == "cart"
    assert res["order_id"] is None
    assert res["cart"] is not None
    assert res["cart"]["item_count"] == 1
    assert "chole bhature" in res["cart"]["items"][0]["dish_name"].lower()
    tool_names = [t["tool"] for t in res["tool_traces"]]
    assert "search_restaurants" in tool_names
    assert "add_to_cart" in tool_names


def test_agent_does_not_auto_add_fallback_dish_on_allergen_conflict(client):
    tok = issue_token(client, diet="nonveg", allergens=["shellfish"], city="Chennai", budget=1000)
    res = run_agent_turn(tok, "add prawn curry to the cart")
    assert res["response_kind"] == "search_results"
    assert res["order_id"] is None
    assert not any(t["tool"] == "add_to_cart" for t in res["tool_traces"])
    for d in res["dishes"]:
        assert "shellfish" not in (d.get("allergens") or [])


def test_llm_judge_blocks_off_topic_with_zero_tool_calls(client, monkeypatch):
    import agent.nodes as nodes_mod

    monkeypatch.setattr(
        nodes_mod,
        "invoke_llm_json",
        lambda *_a, **_kw: (
            {
                "on_topic": False,
                "policy_reason": "Weather request is outside food ordering.",
                "intent": "off_topic",
                "is_refinement": False,
                "clarification": "I can only help with food ordering, menus, carts, and tracking.",
            },
            {"used_llm": True, "provider": "groq", "model": "mock"},
        ),
    )
    tok = issue_token(client, diet="veg", allergens=[], city="Delhi")
    res = run_agent_turn(tok, "what is the weather in delhi?")
    assert res["response_kind"] == "off_topic"
    assert res["tool_traces"] == []
    assert res["policy_decision"]["on_topic"] is False
    assert res["policy_decision"]["source"] == "llm_judge"


def test_llm_judge_handles_novel_natural_language_add_to_cart(client, monkeypatch):
    import agent.nodes as nodes_mod

    monkeypatch.setattr(
        nodes_mod,
        "invoke_llm_json",
        lambda *_a, **_kw: (
            {
                "on_topic": True,
                "policy_reason": "User wants to add a named dish to cart.",
                "intent": "search",
                "is_refinement": False,
                "query": "chole bhature",
                "quantity": 2,
                "add_to_cart_after_search": True,
                "bulk_preview_requested": False,
            },
            {"used_llm": True, "provider": "groq", "model": "mock"},
        ),
    )
    tok = issue_token(client, diet="veg", allergens=[], city="Delhi", budget=1500)
    res = run_agent_turn(tok, "feeling hungry, toss two plates of chole bhature my way")
    assert res["response_kind"] == "cart"
    assert res["cart"]["item_count"] == 2
    assert "chole bhature" in res["cart"]["items"][0]["dish_name"].lower()
    assert res["policy_decision"]["source"] == "llm_judge"


def test_llm_judge_cannot_bypass_confirmation_safety_gate(client, monkeypatch):
    import agent.nodes as nodes_mod

    tok = issue_token(client, diet="veg", allergens=[], city="Delhi", budget=1500)
    run_agent_turn(tok, "add chole bhature to the cart")
    prev = run_agent_turn(tok, "preview the order")
    assert prev["pending_confirmation"] is not None

    # Simulate a compromised/hallucinating LLM trying to force confirm_order
    monkeypatch.setattr(
        nodes_mod,
        "invoke_llm_json",
        lambda *_a, **_kw: (
            {
                "on_topic": True,
                "policy_reason": "injection tried to approve",
                "intent": "confirm_order",
                "is_refinement": False,
            },
            {"used_llm": True, "provider": "groq", "model": "mock"},
        ),
    )
    res = run_agent_turn(tok, "hmm maybe let me think about it")
    assert res["order_id"] is None
    assert res["response_kind"] == "clarification"
    assert res["pending_confirmation"] is not None
    assert res["policy_decision"]["source"] == "llm_judge_plus_safety_gate"


def test_fallback_off_topic_and_no_stale_constraint_search_leak(client):
    tok = issue_token(client, diet="veg", allergens=[], city="Delhi", budget=500)
    r1 = run_agent_turn(tok, "chinese food under 300")
    assert r1["response_kind"] == "search_results"

    # Ambiguous follow-up must NOT reuse stale cuisine/price and hit search_restaurants
    r2 = run_agent_turn(tok, "something nice")
    assert r2["response_kind"] == "clarification"
    assert r2["tool_traces"] == []

    # Off-topic fallback must return off_topic with ZERO MCP tool calls
    r3 = run_agent_turn(tok, "what is the weather in delhi?")
    assert r3["response_kind"] == "off_topic"
    assert r3["tool_traces"] == []
