from __future__ import annotations

from fastapi import APIRouter, Depends, Header, HTTPException, status
from pydantic import BaseModel, Field

from agent.runner import clear_session, get_session_snapshot, run_agent_turn
from backend.app.api.deps import get_current_user
from backend.app.core.security import extract_bearer_token
from backend.app.models.entities import User
from mcp_server.auth import MCPAuthError

router = APIRouter(prefix="/api/agent", tags=["Genie Agent"])


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=2000)


@router.post("/chat")
def chat_with_genie(
    req: ChatRequest,
    user: User = Depends(get_current_user),
    authorization: str | None = Header(default=None, alias="Authorization"),
) -> dict:
    token = extract_bearer_token(authorization)
    try:
        return run_agent_turn(token, req.message.strip())
    except MCPAuthError as exc:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=str(exc)) from exc


@router.get("/session")
def read_agent_session(user: User = Depends(get_current_user)) -> dict:
    return get_session_snapshot(user.id)


@router.post("/reset")
def reset_agent_session(user: User = Depends(get_current_user)) -> dict:
    clear_session(user.id)
    return {"ok": True}
