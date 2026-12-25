from __future__ import annotations

from starlette.responses import JSONResponse
from starlette.routing import Route

from backend.app.core.logging import configure_logging
from mcp_server.server import build_mcp_asgi_app

configure_logging()

app = build_mcp_asgi_app(streamable_http_path="/mcp", stateless_http=True)


async def _health(_request):
    return JSONResponse({"status": "ok", "service": "twiggy-genie-mcp", "endpoint": "/mcp"})


app.routes.insert(0, Route("/health", _health, methods=["GET"]))
