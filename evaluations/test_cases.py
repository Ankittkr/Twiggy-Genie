from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parents[1]
INTENTS_FILE = PROJECT_ROOT / "data" / "intents.json"


@dataclass(frozen=True)
class EvalCase:
    id: int
    profile: dict[str, Any]
    text: str
    expect: dict[str, Any]


def load_eval_cases(intents_path: Path | None = None, limit: int | None = None) -> list[EvalCase]:
    path = intents_path or INTENTS_FILE
    raw = json.loads(path.read_text(encoding="utf-8"))
    cases = [
        EvalCase(
            id=int(item["id"]),
            profile=dict(item["profile"]),
            text=str(item["text"]),
            expect=dict(item.get("expect") or {}),
        )
        for item in raw
    ]
    return cases[:limit] if limit is not None else cases
