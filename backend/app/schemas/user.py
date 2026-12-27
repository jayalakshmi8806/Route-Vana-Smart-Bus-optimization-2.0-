"""Pydantic v2 request and response schemas for authentication and user RBAC."""

from __future__ import annotations

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict, EmailStr, Field

from app.core.security import UserRole


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    firebase_uid: str
    email: Optional[EmailStr] = None
    phone_number: Optional[str] = None
    full_name: str
    auth_provider: str
    role: UserRole
    is_active: bool
    avatar_url: Optional[str] = None
    created_at: datetime
    updated_at: datetime


class AuthSessionResponse(BaseModel):
    authenticated: bool = True
    user: UserResponse


class UserProfileUpdateRequest(BaseModel):
    full_name: Optional[str] = Field(default=None, min_length=2, max_length=120)
    avatar_url: Optional[str] = Field(default=None, max_length=500)
    preferred_language: Optional[str] = Field(default=None, min_length=2, max_length=12)
    accessibility_needs: Optional[str] = Field(default=None, max_length=255)


class RoleAssignmentRequest(BaseModel):
    role: UserRole
    agency_name: Optional[str] = Field(default=None, max_length=160)
    license_number: Optional[str] = Field(default=None, max_length=80)
    driver_license_no: Optional[str] = Field(default=None, max_length=80)
    department: Optional[str] = Field(default=None, max_length=120)


class HealthResponse(BaseModel):
    status: str
    app: str
    environment: str
    database: str
    firebase_configured: bool
