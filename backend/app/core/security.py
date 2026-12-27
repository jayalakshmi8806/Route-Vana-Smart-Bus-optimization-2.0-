"""Firebase Authentication verification and backend RBAC enforcement."""

from __future__ import annotations

import enum
import threading
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Optional

import firebase_admin
from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from firebase_admin import auth as firebase_auth
from firebase_admin import credentials
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.database import get_db
from app.core.exceptions import (
    AuthenticationError,
    AuthorizationError,
    ServiceUnavailableError,
)
from app.core.logging import get_logger

logger = get_logger("routevana.security")
_firebase_lock = threading.Lock()
_bearer_scheme = HTTPBearer(auto_error=False)


class UserRole(str, enum.Enum):
    PASSENGER = "passenger"
    DRIVER = "driver"
    OPERATOR = "operator"
    ADMIN = "admin"


@dataclass(frozen=True)
class FirebaseTokenClaims:
    uid: str
    email: Optional[str]
    phone_number: Optional[str]
    full_name: Optional[str]
    sign_in_provider: str
    email_verified: bool
    role_claim: Optional[str] = None


def _ensure_firebase_app(settings: Settings) -> firebase_admin.App:
    with _firebase_lock:
        try:
            return firebase_admin.get_app()
        except ValueError:
            pass

        cred_path = settings.FIREBASE_CREDENTIALS_PATH.strip()
        options = {"projectId": settings.FIREBASE_PROJECT_ID} if settings.FIREBASE_PROJECT_ID else None

        if cred_path:
            path_obj = Path(cred_path)
            if not path_obj.is_file():
                raise ServiceUnavailableError(
                    "Firebase credentials file configured but not found on server.",
                    code="AUTH_PROVIDER_NOT_CONFIGURED",
                )
            cred = credentials.Certificate(str(path_obj))
            return firebase_admin.initialize_app(cred, options=options)

        if settings.FIREBASE_PROJECT_ID:
            return firebase_admin.initialize_app(options=options)

        raise ServiceUnavailableError(
            "Firebase authentication is not configured. Set FIREBASE_PROJECT_ID or FIREBASE_CREDENTIALS_PATH.",
            code="AUTH_PROVIDER_NOT_CONFIGURED",
        )


def verify_firebase_id_token(token: str, settings: Settings) -> FirebaseTokenClaims:
    """Verify a Firebase ID token and extract normalized claims."""
    app = _ensure_firebase_app(settings)
    try:
        decoded = firebase_auth.verify_id_token(token, app=app, check_revoked=True)
    except firebase_auth.ExpiredIdTokenError as exc:
        raise AuthenticationError("Authentication token has expired.", code="TOKEN_EXPIRED") from exc
    except firebase_auth.RevokedIdTokenError as exc:
        raise AuthenticationError("Authentication token has been revoked.", code="TOKEN_REVOKED") from exc
    except firebase_auth.InvalidIdTokenError as exc:
        raise AuthenticationError("Invalid authentication token.", code="TOKEN_INVALID") from exc
    except Exception as exc:
        logger.warning("Firebase token verification failed: %s", type(exc).__name__)
        raise AuthenticationError("Could not verify authentication token.", code="TOKEN_INVALID") from exc

    uid = decoded.get("uid") or decoded.get("sub")
    if not uid:
        raise AuthenticationError("Token missing subject identifier.", code="TOKEN_INVALID")

    firebase_meta = decoded.get("firebase") or {}
    provider = str(firebase_meta.get("sign_in_provider") or "password")

    return FirebaseTokenClaims(
        uid=str(uid),
        email=decoded.get("email"),
        phone_number=decoded.get("phone_number"),
        full_name=decoded.get("name"),
        sign_in_provider=provider,
        email_verified=bool(decoded.get("email_verified", False)),
        role_claim=decoded.get("role"),
    )


def get_token_verifier(
    settings: Settings = Depends(get_settings),
) -> Callable[[str], FirebaseTokenClaims]:
    """Indirection allowing tests to inject a deterministic token verifier."""
    return lambda token: verify_firebase_id_token(token, settings)


def _sync_or_create_user(db: Session, claims: FirebaseTokenClaims):
    from app.models.user import Passenger, User  # local import avoids circular dependency

    user = db.query(User).filter(User.firebase_uid == claims.uid).first()
    if user is None:
        # Security invariant: self-registered users ALWAYS start as `passenger`.
        # Elevated roles require explicit admin assignment or verified custom claims.
        initial_role = UserRole.PASSENGER.value
        if claims.role_claim in {r.value for r in UserRole}:
            initial_role = claims.role_claim

        user = User(
            firebase_uid=claims.uid,
            email=claims.email,
            phone_number=claims.phone_number,
            full_name=claims.full_name or "RouteVana Commuter",
            auth_provider=claims.sign_in_provider,
            role=initial_role,
            is_active=True,
        )
        db.add(user)
        db.flush()

        if initial_role == UserRole.PASSENGER.value:
            db.add(Passenger(user_id=user.id))

        db.commit()
        db.refresh(user)
        return user

    updated = False
    if claims.email and user.email != claims.email:
        user.email = claims.email
        updated = True
    if claims.phone_number and user.phone_number != claims.phone_number:
        user.phone_number = claims.phone_number
        updated = True
    if claims.full_name and not user.full_name:
        user.full_name = claims.full_name
        updated = True
    if updated:
        db.commit()
        db.refresh(user)

    return user


def get_current_user(
    credentials_obj: Optional[HTTPAuthorizationCredentials] = Depends(_bearer_scheme),
    verifier: Callable[[str], FirebaseTokenClaims] = Depends(get_token_verifier),
    db: Session = Depends(get_db),
):
    if credentials_obj is None or credentials_obj.scheme.lower() != "bearer" or not credentials_obj.credentials:
        raise AuthenticationError("Missing or invalid Bearer token.", code="MISSING_BEARER_TOKEN")

    claims = verifier(credentials_obj.credentials)
    user = _sync_or_create_user(db, claims)

    if not user.is_active:
        raise AuthorizationError("User account is disabled.", code="USER_DISABLED")

    return user


def require_roles(*allowed_roles: UserRole):
    """Dependency factory enforcing RBAC role membership."""
    allowed_values = {role.value for role in allowed_roles}

    def _role_guard(current_user=Depends(get_current_user)):
        if current_user.role not in allowed_values:
            raise AuthorizationError(
                f"Role '{current_user.role}' is not authorized for this resource.",
                code="INSUFFICIENT_ROLE",
            )
        return current_user

    return _role_guard
