from __future__ import annotations

from contextvars import ContextVar

from sqlalchemy.orm import Session

from backend.app.core.database import get_session_factory
from backend.app.core.security import (
    TokenValidationError,
    decode_access_token,
)
from backend.app.models.entities import User, UserProfile
from backend.app.repositories import user_repo

# Used strictly for authenticated in-process calls (e.g. unit tests / embedded transport)
_current_user_id_var: ContextVar[str | None] = ContextVar("mcp_current_user_id", default=None)


class MCPAuthError(Exception):
    """Raised when an MCP request lacks a valid bearer token."""


def resolve_user_from_token(token: str, db: Session | None = None) -> tuple[User, UserProfile]:
    """Validate JWT signature/expiry and resolve server-side User + UserProfile."""
    try:
        payload = decode_access_token(token)
    except TokenValidationError as exc:
        raise MCPAuthError(str(exc)) from exc

    user_id = str(payload["sub"])
    own_session = db is None
    session = db or get_session_factory()()
    try:
        user = user_repo.get_user_by_id(session, user_id)
        if user is None:
            raise MCPAuthError("Authenticated user does not exist.")
        profile = user_repo.get_profile_by_user_id(session, user_id)
        if profile is None:
            raise MCPAuthError("Authenticated user profile does not exist.")
        return user, profile
    finally:
        if own_session:
            session.close()


def extract_bearer_from_headers(headers: dict[str, str] | None) -> str:
    if not headers:
        raise MCPAuthError("Missing Authorization header.")
    auth_val = None
    for k, v in headers.items():
        if k.lower() == "authorization":
            auth_val = v
            break
    if not auth_val:
        raise MCPAuthError("Missing Authorization header.")
    parts = auth_val.strip().split(" ", 1)
    if len(parts) != 2 or parts[0].lower() != "bearer" or not parts[1].strip():
        raise MCPAuthError("Authorization header must use Bearer scheme.")
    return parts[1].strip()


def resolve_user_id_from_context(headers: dict[str, str] | None) -> str:
    """Resolve authenticated user_id from request headers or active ContextVar."""
    ctx_user = _current_user_id_var.get()
    if ctx_user:
        return ctx_user
    token = extract_bearer_from_headers(headers)
    user, _profile = resolve_user_from_token(token)
    return user.id


def set_context_user_id(user_id: str | None):
    return _current_user_id_var.set(user_id)


def reset_context_user_id(token) -> None:
    _current_user_id_var.reset(token)
