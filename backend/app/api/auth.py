from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from backend.app.api.deps import get_current_user
from backend.app.core.database import get_db
from backend.app.models.entities import User
from backend.app.schemas.auth import (
    EvalTokenRequest,
    EvalTokenResponse,
    ProfileRead,
    ProfileUpdate,
)
from backend.app.services import auth_service

router = APIRouter(prefix="/api", tags=["Auth & Profile"])


@router.post("/eval/token", response_model=EvalTokenResponse, status_code=status.HTTP_201_CREATED)
def create_eval_token(
    req: EvalTokenRequest,
    db: Session = Depends(get_db),
) -> EvalTokenResponse:
    """Create a fresh evaluation user + profile and return a signed JWT bearer token."""
    return auth_service.issue_eval_token(db, req)


@router.get("/profile", response_model=ProfileRead)
def read_profile(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ProfileRead:
    try:
        return auth_service.get_profile(db, user.id)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.put("/profile", response_model=ProfileRead)
def update_profile(
    req: ProfileUpdate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ProfileRead:
    try:
        return auth_service.update_profile(db, user.id, req)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
