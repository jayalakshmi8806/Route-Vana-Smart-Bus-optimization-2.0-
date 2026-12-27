"""User profile and admin RBAC management endpoints."""

from __future__ import annotations

from typing import List

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.exceptions import ConflictError, NotFoundError
from app.core.security import UserRole, get_current_user, require_roles
from app.models.user import Administrator, Driver, Operator, Passenger, User
from app.schemas.user import RoleAssignmentRequest, UserProfileUpdateRequest, UserResponse

router = APIRouter(prefix="/users", tags=["users"])


@router.get("/me", response_model=UserResponse)
def get_my_profile(current_user: User = Depends(get_current_user)) -> UserResponse:
    return UserResponse.model_validate(current_user)


@router.patch("/me", response_model=UserResponse)
def update_my_profile(
    payload: UserProfileUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> UserResponse:
    if payload.full_name is not None:
        current_user.full_name = payload.full_name
    if payload.avatar_url is not None:
        current_user.avatar_url = payload.avatar_url

    if current_user.passenger_profile is not None:
        if payload.preferred_language is not None:
            current_user.passenger_profile.preferred_language = payload.preferred_language
        if payload.accessibility_needs is not None:
            current_user.passenger_profile.accessibility_needs = payload.accessibility_needs

    db.commit()
    db.refresh(current_user)
    return UserResponse.model_validate(current_user)


@router.get("", response_model=List[UserResponse])
def list_users(
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    _admin: User = Depends(require_roles(UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> List[UserResponse]:
    rows = db.query(User).order_by(User.created_at.desc()).offset(offset).limit(limit).all()
    return [UserResponse.model_validate(row) for row in rows]


@router.post("/{user_id}/role", response_model=UserResponse)
def assign_user_role(
    user_id: str,
    payload: RoleAssignmentRequest,
    _admin: User = Depends(require_roles(UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> UserResponse:
    target = db.query(User).filter(User.id == user_id).first()
    if target is None:
        raise NotFoundError(f"User '{user_id}' not found.", code="USER_NOT_FOUND")

    target.role = payload.role.value

    if payload.role == UserRole.PASSENGER and target.passenger_profile is None:
        db.add(Passenger(user_id=target.id))
    elif payload.role == UserRole.OPERATOR and target.operator_profile is None:
        if not payload.agency_name or not payload.license_number:
            raise ConflictError(
                "agency_name and license_number are required when promoting to operator.",
                code="MISSING_OPERATOR_METADATA",
            )
        db.add(
            Operator(
                user_id=target.id,
                agency_name=payload.agency_name,
                license_number=payload.license_number,
            )
        )
    elif payload.role == UserRole.DRIVER and target.driver_profile is None:
        if not payload.driver_license_no:
            raise ConflictError(
                "driver_license_no is required when promoting to driver.",
                code="MISSING_DRIVER_METADATA",
            )
        db.add(Driver(user_id=target.id, driver_license_no=payload.driver_license_no))
    elif payload.role == UserRole.ADMIN and target.admin_profile is None:
        db.add(
            Administrator(
                user_id=target.id,
                department=payload.department or "Smart Mobility Authority",
            )
        )

    db.commit()
    db.refresh(target)
    return UserResponse.model_validate(target)
