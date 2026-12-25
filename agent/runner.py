from __future__ import annotations

import time
from threading import Lock
from typing import Any

from agent.graph import compiled_agent_graph
from agent.state import AgentState
from backend.app.core.logging import redact_value
from mcp_server.auth import resolve_user_from_token

# Per-user isolated multi-turn conversation state (keyed strictly by server-verified user_id)
_sessions: dict[str, dict[str, Any]] = {}
_sessions_lock = Lock()


def clear_session(user_id: str) -> None:
    with _sessions_lock:
        _sessions.pop(user_id, None)


def get_session_snapshot(user_id: str) -> dict[str, Any]:
    with _sessions_lock:
        s = _sessions.get(user_id)
        if not s:
            return {"messages": [], "pending_confirmation": None, "order_id": None}
        return redact_value(
            {
                "messages": list(s.get("messages") or []),
                "pending_confirmation": s.get("pending_confirmation"),
                "order_id": s.get("order_id"),
                "latest_order": s.get("latest_order"),
                "agent_stage": s.get("agent_stage"),
            }
        )


def sync_session_after_external_cart_change(user_id: str) -> None:
    """Clear pending preview if cart was mutated directly via REST API / UI buttons."""
    with _sessions_lock:
        s = _sessions.get(user_id)
        if s:
            s["confirmation_id"] = None
            s["pending_confirmation"] = None
            s["high_value_prompted"] = False


def sync_session_after_external_order(user_id: str, order: dict[str, Any]) -> None:
    with _sessions_lock:
        s = _sessions.setdefault(user_id, {})
        s["confirmation_id"] = None
        s["pending_confirmation"] = None
        s["high_value_prompted"] = False
        s["order_id"] = order.get("id")
        s["latest_order"] = order


def run_agent_turn(
    bearer_token: str,
    user_message: str,
    *,
    mcp_transport: str = "inprocess",
    session_override: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Execute one conversational turn through the compiled LangGraph agent."""
    start = time.perf_counter()
    user, profile = resolve_user_from_token(bearer_token)

    with _sessions_lock:
        prev = dict(session_override if session_override is not None else _sessions.get(user.id, {}))

    messages = list(prev.get("messages") or [])
    messages.append({"role": "user", "content": user_message})

    initial_state: AgentState = {
        "messages": messages,
        "latest_user_message": user_message,
        "user_token": bearer_token,
        "user_context": {
            "user_id": user.id,
            "diet": profile.diet,
            "allergens": list(profile.allergens or []),
            "city": profile.city,
            "budget": float(profile.budget) if profile.budget is not None else None,
            "has_delivery_coords": (
                profile.delivery_latitude is not None and profile.delivery_longitude is not None
            ),
        },
        "parsed_constraints": dict(prev.get("parsed_constraints") or {}),
        "selected_restaurant": prev.get("selected_restaurant"),
        "search_results_restaurants": list(prev.get("search_results_restaurants") or []),
        "selected_dishes": list(prev.get("selected_dishes") or []),
        "validated_dishes": list(prev.get("validated_dishes") or []),
        "last_added_item": prev.get("last_added_item"),
        "current_cart": prev.get("current_cart"),
        "confirmation_id": prev.get("confirmation_id"),
        "pending_confirmation": prev.get("pending_confirmation"),
        "high_value_prompted": bool(prev.get("high_value_prompted", False)),
        "order_id": prev.get("order_id"),
        "latest_order": prev.get("latest_order"),
        "tool_results": [],
        "tool_traces": [],
        "errors": [],
        "mcp_transport": mcp_transport,
    }

    final_state = compiled_agent_graph.invoke(initial_state)
    elapsed_ms = round((time.perf_counter() - start) * 1000, 2)

    reply = final_state.get("assistant_reply") or "I'm ready to help with your food order."
    updated_messages = [
        *messages,
        {
            "role": "assistant",
            "content": reply,
            "kind": final_state.get("response_kind", "message"),
        },
    ]

    saved_state = {
        "messages": updated_messages,
        "parsed_constraints": final_state.get("parsed_constraints") or {},
        "selected_restaurant": final_state.get("selected_restaurant"),
        "search_results_restaurants": final_state.get("search_results_restaurants") or [],
        "selected_dishes": final_state.get("selected_dishes") or [],
        "validated_dishes": final_state.get("validated_dishes") or [],
        "last_added_item": final_state.get("last_added_item"),
        "current_cart": final_state.get("current_cart"),
        "confirmation_id": final_state.get("confirmation_id"),
        "pending_confirmation": final_state.get("pending_confirmation"),
        "high_value_prompted": bool(final_state.get("high_value_prompted", False)),
        "order_id": final_state.get("order_id"),
        "latest_order": final_state.get("latest_order"),
        "agent_stage": final_state.get("agent_stage"),
    }
    if session_override is None:
        with _sessions_lock:
            _sessions[user.id] = saved_state

    response = {
        "reply": reply,
        "response_kind": final_state.get("response_kind", "message"),
        "agent_stage": final_state.get("agent_stage", "understand"),
        "intent": final_state.get("current_intent"),
        "restaurants": final_state.get("search_results_restaurants") or [],
        "dishes": final_state.get("validated_dishes") or [],
        "cart": final_state.get("current_cart"),
        "pending_confirmation": final_state.get("pending_confirmation"),
        "order": final_state.get("latest_order"),
        "order_id": final_state.get("order_id"),
        "errors": final_state.get("errors") or [],
        "tool_traces": final_state.get("tool_traces") or [],
        "latency_ms": elapsed_ms,
        "llm_usage": final_state.get("llm_usage") or {},
        "policy_decision": final_state.get("policy_decision") or {},
    }
    return redact_value(response)
