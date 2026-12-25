from __future__ import annotations

from typing import Any, Literal, TypedDict

IntentType = Literal[
    "search",
    "menu",
    "add_to_cart",
    "update_cart",
    "remove_from_cart",
    "view_cart",
    "preview_order",
    "confirm_order",
    "reject_order",
    "track_order",
    "cancel_order",
    "clarify",
    "greeting",
    "off_topic",
]


class ToolTraceEntry(TypedDict, total=False):
    tool: str
    node: str
    inputs: dict[str, Any]
    output: dict[str, Any]
    ok: bool
    latency_ms: float
    error: str | None


class AgentState(TypedDict, total=False):
    # Conversation & auth context (user_token is NEVER placed in traces/responses)
    messages: list[dict[str, Any]]
    latest_user_message: str
    user_token: str
    user_context: dict[str, Any]

    # Parsed understanding & multi-turn state
    current_intent: IntentType
    parsed_constraints: dict[str, Any]
    selected_restaurant: dict[str, Any] | None
    search_results_restaurants: list[dict[str, Any]]
    selected_dishes: list[dict[str, Any]]
    validated_dishes: list[dict[str, Any]]
    rejected_reasons: list[str]
    last_added_item: dict[str, Any] | None

    # Cart, preview, confirmation, order
    current_cart: dict[str, Any] | None
    pending_clarification: str | None
    confirmation_id: str | None
    pending_confirmation: dict[str, Any] | None
    high_value_prompted: bool
    order_id: str | None
    latest_order: dict[str, Any] | None

    # Output, routing & observability
    assistant_reply: str
    agent_stage: str
    response_kind: str
    tool_results: list[dict[str, Any]]
    tool_traces: list[ToolTraceEntry]
    errors: list[str]
    llm_usage: dict[str, Any]
    policy_decision: dict[str, Any]
    next_route: str
    mcp_transport: str
