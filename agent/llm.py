from __future__ import annotations

import json
import re
from typing import Any

from backend.app.core.config import get_settings
from backend.app.core.logging import get_logger

logger = get_logger(__name__)

# Rough illustrative pricing per 1M tokens for evaluation reporting
MODEL_COST_USD_PER_1M: dict[str, tuple[float, float]] = {
    "openai/gpt-oss-20b": (0.10, 0.30),
    "openai/gpt-oss-120b": (0.15, 0.60),
    "qwen/qwen3.8-27b": (0.20, 0.60),
    "gemini-2.5-flash": (0.15, 0.60),
    "gemini-2.0-flash": (0.10, 0.40),
}


def estimate_cost_usd(model: str, input_tokens: int, output_tokens: int) -> float | None:
    rates = MODEL_COST_USD_PER_1M.get(model)
    if not rates:
        return None
    in_rate, out_rate = rates
    return round((input_tokens / 1_000_000) * in_rate + (output_tokens / 1_000_000) * out_rate, 6)


def get_chat_model(temperature: float = 0.0):
    """Instantiate configured LangChain chat model (Groq or Gemini)."""
    settings = get_settings()
    provider = settings.llm_provider.lower()
    if provider == "groq":
        if not settings.groq_api_key:
            return None, "groq", settings.groq_model
        from langchain_groq import ChatGroq

        return (
            ChatGroq(
                api_key=settings.groq_api_key,
                model=settings.groq_model,
                temperature=temperature,
                timeout=20,
                max_retries=1,
            ),
            "groq",
            settings.groq_model,
        )
    if provider == "gemini":
        if not settings.effective_gemini_key:
            return None, "gemini", settings.gemini_model
        from langchain_google_genai import ChatGoogleGenerativeAI

        return (
            ChatGoogleGenerativeAI(
                google_api_key=settings.effective_gemini_key,
                model=settings.gemini_model,
                temperature=temperature,
                timeout=20,
            ),
            "gemini",
            settings.gemini_model,
        )
    return None, provider, ""


def extract_json_object(raw: str) -> dict[str, Any] | None:
    if not raw:
        return None
    text = raw.strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*", "", text)
        text = re.sub(r"\s*```$", "", text)
    try:
        parsed = json.loads(text)
        return parsed if isinstance(parsed, dict) else None
    except json.JSONDecodeError:
        match = re.search(r"\{.*\}", text, re.DOTALL)
        if not match:
            return None
        try:
            parsed = json.loads(match.group(0))
            return parsed if isinstance(parsed, dict) else None
        except json.JSONDecodeError:
            return None


def invoke_llm_json(
    system_prompt: str,
    user_prompt: str,
    *,
    temperature: float = 0.0,
) -> tuple[dict[str, Any] | None, dict[str, Any]]:
    """Invoke configured LLM expecting JSON; return (parsed_dict_or_None, usage_info)."""
    model, provider, model_name = get_chat_model(temperature=temperature)
    usage: dict[str, Any] = {
        "provider": provider,
        "model": model_name,
        "input_tokens": 0,
        "output_tokens": 0,
        "estimated_cost_usd": 0.0,
        "used_llm": False,
    }
    if model is None:
        return None, usage

    try:
        from langchain_core.messages import HumanMessage, SystemMessage

        resp = model.invoke([SystemMessage(content=system_prompt), HumanMessage(content=user_prompt)])
        content = resp.content if isinstance(resp.content, str) else str(resp.content)
        parsed = extract_json_object(content)

        meta = getattr(resp, "usage_metadata", None) or {}
        in_tok = int(meta.get("input_tokens", 0) or 0)
        out_tok = int(meta.get("output_tokens", 0) or 0)
        usage.update(
            {
                "input_tokens": in_tok,
                "output_tokens": out_tok,
                "estimated_cost_usd": estimate_cost_usd(model_name, in_tok, out_tok) or 0.0,
                "used_llm": True,
            }
        )
        return parsed, usage
    except Exception as exc:
        logger.warning("llm_invoke_failed", provider=provider, error=type(exc).__name__, detail=str(exc)[:180])
        usage["error"] = f"{type(exc).__name__}"
        return None, usage
