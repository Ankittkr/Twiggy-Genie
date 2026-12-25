from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy.exc import SQLAlchemyError

from backend.app.api import agent_api, auth, cart, catalog, health, orders
from backend.app.core.config import get_settings
from backend.app.core.logging import configure_logging, get_logger
from backend.app.services.guardrails import GuardrailViolation
from mcp_server.server import build_mcp_asgi_app

settings = get_settings()
configure_logging(settings.log_level)
logger = get_logger(__name__)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    logger.info("app_starting", env=settings.app_env, llm_provider=settings.llm_provider)
    yield
    logger.info("app_stopping")


def create_app() -> FastAPI:
    app = FastAPI(
        title=settings.app_name,
        version="1.0.0",
        description=(
            "Twiggy Genie Commerce API — deterministic backend source of truth for restaurant discovery, "
            "menu browsing, dietary/allergen guardrails, carts, secure two-phase order confirmation, "
            "order tracking, MCP tools (/mcp), and LangGraph conversational agent (/api/agent/chat)."
        ),
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.exception_handler(GuardrailViolation)
    async def guardrail_handler(_request: Request, exc: GuardrailViolation) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content={"detail": {"code": exc.code, "message": exc.message, "details": exc.details}},
        )

    @app.exception_handler(SQLAlchemyError)
    async def sqlalchemy_handler(_request: Request, exc: SQLAlchemyError) -> JSONResponse:
        logger.error("database_error", error=type(exc).__name__)
        return JSONResponse(
            status_code=500,
            content={"detail": {"code": "DATABASE_ERROR", "message": "A database error occurred."}},
        )

    app.include_router(health.router)
    app.include_router(auth.router)
    app.include_router(catalog.router)
    app.include_router(cart.router)
    app.include_router(orders.router)
    app.include_router(agent_api.router)

    if settings.mcp_mount_in_api:
        mcp_app = build_mcp_asgi_app(streamable_http_path="/", stateless_http=True)
        app.mount("/mcp", mcp_app)

    return app


app = create_app()
