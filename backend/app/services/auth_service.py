from __future__ import annotations

import uuid
from decimal import Decimal

from sqlalchemy.orm import Session

from backend.app.core.security import create_access_token
from backend.app.models.entities import UserProfile
from backend.app.repositories import user_repo
from backend.app.schemas.auth import (
    EvalTokenRequest,
    EvalTokenResponse,
    ProfileRead,
    ProfileUpdate,
)


def to_profile_read(profile: UserProfile) -> ProfileRead:
    return ProfileRead(
        user_id=profile.user_id,
        diet=profile.diet,  # type: ignore[arg-type]
        allergens=list(profile.allergens or []),
        city=profile.city,
        budget=float(profile.budget) if profile.budget is not None else None,
        delivery_latitude=profile.delivery_latitude,
        delivery_longitude=profile.delivery_longitude,
        delivery_address=profile.delivery_address,
        created_at=profile.created_at,
        updated_at=profile.updated_at,
    )


def issue_eval_token(db: Session, req: EvalTokenRequest) -> EvalTokenResponse:
    eval_email = f"eval_{uuid.uuid4().hex[:16]}@twiggy-genie.local"
    user, _profile = user_repo.create_eval_user_with_profile(
        db,
        email=eval_email,
        diet=req.diet,
        allergens=req.allergens,
        city=req.city,
        budget=req.budget,
        delivery_latitude=req.delivery_latitude,
        delivery_longitude=req.delivery_longitude,
        delivery_address=req.delivery_address,
    )
    token, expires_at = create_access_token(user.id)
    return EvalTokenResponse(token=token, expires_at=expires_at)


def get_profile(db: Session, user_id: str) -> ProfileRead:
    profile = user_repo.get_profile_by_user_id(db, user_id)
    if profile is None:
        raise ValueError(f"Profile not found for user {user_id}")
    return to_profile_read(profile)


def update_profile(db: Session, user_id: str, req: ProfileUpdate) -> ProfileRead:
    profile = user_repo.get_profile_by_user_id(db, user_id)
    if profile is None:
        raise ValueError(f"Profile not found for user {user_id}")

    data = req.model_dump(exclude_unset=True)
    for field, value in data.items():
        if field == "budget":
            profile.budget = Decimal(str(value)) if value is not None else None
        else:
            setattr(profile, field, value)

    db.add(profile)
    db.commit()
    db.refresh(profile)
    return to_profile_read(profile)
