from __future__ import annotations

import asyncio
import json
import time
from typing import Any

from backend.app.core.config import get_settings
from backend.app.core.logging import redact_value
from mcp_server.auth import (
    MCPAuthError,
    reset_context_user_id,
    resolve_user_from_token,
    set_context_user_id,
)
from mcp_server.server import mcp_server


def _extract_tool_payload(call_result: Any) -> dict[str, Any]:
    """Normalize MCP SDK CallToolResult into a Python dict."""
    if isinstance(call_result, dict):
        return call_result
    # In MCP SDK v2, CallToolResult may have structuredContent or content list
    structured = getattr(call_result, "structuredContent", None) or getattr(
        call_result, "structured_content", None
    )
    if isinstance(structured, dict):
        if "result" in structured and len(structured) == 1 and isinstance(structured["result"], dict):
            return structured["result"]
        return structured
    content = getattr(call_result, "content", None)
    if isinstance(content, list) and content:
        for block in content:
            text = getattr(block, "text", None)
            if isinstance(text, str):
                try:
                    parsed = json.loads(text)
                    if isinstance(parsed, dict):
                        return parsed
                except json.JSONDecodeError:
                    return {"ok": not bool(getattr(call_result, "isError", False)), "raw_text": text}
    if isinstance(call_result, tuple) and call_result:
        # Some MCP versions return (content_list, structured_dict)
        if len(call_result) >= 2 and isinstance(call_result[1], dict):
            return call_result[1]
        if isinstance(call_result[0], list) and call_result[0]:
            text = getattr(call_result[0][0], "text", None)
            if isinstance(text, str):
                try:
                    parsed = json.loads(text)
                    if isinstance(parsed, dict):
                        return parsed
                except json.JSONDecodeError:
                    return {"ok": True, "raw_text": text}
    return {"ok": False, "error": {"code": "UNEXPECTED_MCP_RESULT", "message": str(call_result)}}


def _run_async(coro):
    """Run an async coroutine safely whether or not an event loop is already active."""
    try:
        asyncio.get_running_loop()
    except RuntimeError:
        return asyncio.run(coro)
    import concurrent.futures

    with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
        return pool.submit(asyncio.run, coro).result()


async def _call_via_http(
    tool_name: str,
    arguments: dict[str, Any],
    bearer_token: str,
    url: str,
) -> dict[str, Any]:
    import httpx2
    from mcp import ClientSession
    from mcp.client.streamable_http import streamable_http_client

    headers = {"Authorization": f"Bearer {bearer_token}"}
    async with httpx2.AsyncClient(headers=headers, timeout=30.0) as client:
        async with streamable_http_client(url, http_client=client) as (read, write):
            async with ClientSession(read, write) as session:
                await session.initialize()
                result = await session.call_tool(tool_name, arguments=arguments)
                return _extract_tool_payload(result)


async def _call_via_inprocess_mcp(
    tool_name: str,
    arguments: dict[str, Any],
    bearer_token: str,
) -> dict[str, Any]:
    """Execute the real registered MCPServer tool after strict bearer-token verification."""
    try:
        user, _profile = resolve_user_from_token(bearer_token)
    except MCPAuthError as exc:
        return {"ok": False, "error": {"code": "UNAUTHORIZED", "message": str(exc)}}

    cv_tok = set_context_user_id(user.id)
    try:
        result = await mcp_server.call_tool(tool_name, arguments)
        return _extract_tool_payload(result)
    finally:
        reset_context_user_id(cv_tok)


def call_mcp_tool(
    tool_name: str,
    arguments: dict[str, Any],
    *,
    bearer_token: str,
    node: str,
    transport: str = "inprocess",
) -> tuple[dict[str, Any], dict[str, Any]]:
    """
    Invoke a Twiggy Genie MCP tool and return (result_dict, sanitized_trace_entry).
    Never exposes bearer tokens or secrets in traces.
    """
    settings = get_settings()
    start = time.perf_counter()
    clean_args = {k: v for k, v in arguments.items() if v is not None}

    try:
        if transport == "http":
            payload = _run_async(
                _call_via_http(tool_name, clean_args, bearer_token, settings.mcp_server_url)
            )
        else:
            payload = _run_async(_call_via_inprocess_mcp(tool_name, clean_args, bearer_token))
    except Exception as exc:
        elapsed_ms = round((time.perf_counter() - start) * 1000, 2)
        err_msg = f"{type(exc).__name__}: {str(exc)[:200]}"
        payload = {"ok": False, "error": {"code": "MCP_CALL_ERROR", "message": err_msg}}
        trace = {
            "tool": tool_name,
            "node": node,
            "inputs": redact_value(clean_args),
            "output": redact_value(payload),
            "ok": False,
            "latency_ms": elapsed_ms,
            "error": err_msg,
        }
        return payload, trace

    elapsed_ms = round((time.perf_counter() - start) * 1000, 2)
    ok = bool(payload.get("ok", True)) if isinstance(payload, dict) else False
    err_text = None
    if not ok and isinstance(payload, dict):
        err_obj = payload.get("error") or {}
        err_text = err_obj.get("message") if isinstance(err_obj, dict) else str(err_obj)

    trace = {
        "tool": tool_name,
        "node": node,
        "inputs": redact_value(clean_args),
        "output": redact_value(_summarize_for_trace(payload)),
        "ok": ok,
        "latency_ms": elapsed_ms,
        "error": err_text,
    }
    return payload, trace


def _summarize_for_trace(payload: dict[str, Any]) -> dict[str, Any]:
    """Keep debug traces informative yet concise."""
    if not isinstance(payload, dict):
        return {"raw": str(payload)[:400]}
    out = dict(payload)
    if "restaurants" in out and isinstance(out["restaurants"], list) and len(out["restaurants"]) > 5:
        out["restaurants"] = out["restaurants"][:5]
        out["restaurants_truncated"] = True
    if "safe_dishes" in out and isinstance(out["safe_dishes"], list) and len(out["safe_dishes"]) > 5:
        out["safe_dishes"] = out["safe_dishes"][:5]
        out["safe_dishes_truncated"] = True
    if "dishes" in out and isinstance(out["dishes"], list) and len(out["dishes"]) > 8:
        out["dishes"] = out["dishes"][:8]
        out["dishes_truncated"] = True
    return out
