"""Authentication session verification endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends

from app.core.security import get_current_user
from app.models.user import User
from app.schemas.user import AuthSessionResponse, UserResponse

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/session", response_model=AuthSessionResponse)
def verify_auth_session(current_user: User = Depends(get_current_user)) -> AuthSessionResponse:
    """Verify Firebase Bearer token and return synchronized user & RBAC role."""
    return AuthSessionResponse(
        authenticated=True,
        user=UserResponse.model_validate(current_user),
    )
