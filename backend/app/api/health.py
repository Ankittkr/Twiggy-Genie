from __future__ import annotations

from fastapi import APIRouter

from backend.app.core.config import get_settings
from backend.app.core.database import check_db_health

router = APIRouter(tags=["Health"])


@router.get("/health")
@router.get("/api/health")
def health_check() -> dict[str, str | bool]:
    settings = get_settings()
    db_ok = check_db_health()
    return {
        "status": "ok" if db_ok else "degraded",
        "service": settings.app_name,
        "database_connected": db_ok,
        "llm_provider": settings.llm_provider,
    }
