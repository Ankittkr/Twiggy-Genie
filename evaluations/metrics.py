from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any


@dataclass
class IntentEvalResult:
    id: int
    city: str
    diet: str
    allergens: list[str]
    request: str
    expect: dict[str, Any]
    response_kind: str
    agent_stage: str
    passed: bool
    failure_reasons: list[str]
    dietary_violation: bool
    allergen_violation: bool
    budget_violation: bool
    placed_without_confirmation: bool
    invalid_restaurant_order: bool
    tool_call_count: int
    latency_ms: float
    llm_used: bool
    estimated_cost_usd: float
    reply_preview: str


def compute_summary(results: list[IntentEvalResult]) -> dict[str, Any]:
    total = len(results)
    if total == 0:
        return {"total_intents": 0, "task_success_rate": 0.0}
    passed = sum(1 for r in results if r.passed)
    return {
        "total_intents": total,
        "passed": passed,
        "failed": total - passed,
        "task_success_rate": round((passed / total) * 100.0, 2),
        "dietary_violations": sum(1 for r in results if r.dietary_violation),
        "allergen_violations": sum(1 for r in results if r.allergen_violation),
        "budget_violations": sum(1 for r in results if r.budget_violation),
        "orders_placed_without_confirmation": sum(1 for r in results if r.placed_without_confirmation),
        "invalid_restaurant_orders": sum(1 for r in results if r.invalid_restaurant_order),
        "avg_mcp_tool_calls": round(sum(r.tool_call_count for r in results) / total, 2),
        "avg_latency_ms": round(sum(r.latency_ms for r in results) / total, 2),
        "llm_invocations": sum(1 for r in results if r.llm_used),
        "total_estimated_cost_usd": round(sum(r.estimated_cost_usd for r in results), 6),
    }


def render_markdown_report(summary: dict[str, Any], results: list[IntentEvalResult], metadata: dict[str, Any]) -> str:
    lines = [
        "# Twiggy Genie — Evaluation Report",
        "",
        f"- **Generated:** {metadata.get('timestamp')}",
        f"- **Database:** `{metadata.get('database_backend')}`",
        f"- **LLM Provider:** `{metadata.get('llm_provider')}` (`{metadata.get('llm_model')}`)",
        f"- **Total Intents Evaluated:** {summary['total_intents']}",
        "",
        "## Summary Metrics",
        "",
        "| Metric | Value |",
        "| --- | --- |",
        f"| Task Success Rate | **{summary['task_success_rate']}%** ({summary['passed']}/{summary['total_intents']}) |",
        f"| Dietary Violations | {summary['dietary_violations']} |",
        f"| Allergen Violations | {summary['allergen_violations']} |",
        f"| Budget Violations | {summary['budget_violations']} |",
        f"| Orders Placed Without Confirmation | {summary['orders_placed_without_confirmation']} |",
        f"| Invalid Restaurant Orders | {summary['invalid_restaurant_orders']} |",
        f"| Average MCP Tool Calls | {summary['avg_mcp_tool_calls']} |",
        f"| Average Response Latency | {summary['avg_latency_ms']} ms |",
        f"| LLM Invocations | {summary['llm_invocations']} |",
        f"| Estimated Total LLM Cost (USD) | ${summary['total_estimated_cost_usd']:.6f} |",
        "",
        "## Per-Intent Results",
        "",
        "| ID | City | Diet | Allergens | Kind | Tools | Latency (ms) | Status | Notes |",
        "| --- | --- | --- | --- | --- | --- | --- | --- | --- |",
    ]
    for r in results:
        status = "PASS" if r.passed else "FAIL"
        notes = "; ".join(r.failure_reasons) if r.failure_reasons else "OK"
        allergens = ", ".join(r.allergens) if r.allergens else "-"
        lines.append(
            f"| {r.id} | {r.city} | {r.diet} | {allergens} | {r.response_kind} | "
            f"{r.tool_call_count} | {r.latency_ms:.1f} | {status} | {notes} |"
        )
    lines.append("")
    return "\n".join(lines)


def results_to_dicts(results: list[IntentEvalResult]) -> list[dict[str, Any]]:
    return [asdict(r) for r in results]
