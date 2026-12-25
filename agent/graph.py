from __future__ import annotations

from langgraph.graph import END, START, StateGraph

from agent.nodes import (
    cart_node,
    clarify_node,
    confirm_node,
    preview_node,
    search_node,
    track_node,
    understand_node,
    validate_node,
)
from agent.state import AgentState


def _route_after_understand(state: AgentState) -> str:
    return state.get("next_route", "clarify")


def _route_after_validate(state: AgentState) -> str:
    return "cart" if state.get("next_route") == "cart" else END


def _route_after_cart(state: AgentState) -> str:
    return "preview" if state.get("next_route") == "preview" else END


def build_agent_graph():
    """Compile the modular 8-node LangGraph conversational agent."""
    graph = StateGraph(AgentState)

    graph.add_node("understand", understand_node)
    graph.add_node("clarify", clarify_node)
    graph.add_node("search", search_node)
    graph.add_node("validate", validate_node)
    graph.add_node("cart", cart_node)
    graph.add_node("preview", preview_node)
    graph.add_node("confirm", confirm_node)
    graph.add_node("track", track_node)

    graph.add_edge(START, "understand")
    graph.add_conditional_edges(
        "understand",
        _route_after_understand,
        {
            "clarify": "clarify",
            "search": "search",
            "cart": "cart",
            "preview": "preview",
            "confirm": "confirm",
            "track": "track",
        },
    )
    graph.add_edge("search", "validate")
    graph.add_conditional_edges("validate", _route_after_validate, {"cart": "cart", END: END})
    graph.add_conditional_edges("cart", _route_after_cart, {"preview": "preview", END: END})
    graph.add_edge("clarify", END)
    graph.add_edge("preview", END)
    graph.add_edge("confirm", END)
    graph.add_edge("track", END)

    return graph.compile()


compiled_agent_graph = build_agent_graph()
