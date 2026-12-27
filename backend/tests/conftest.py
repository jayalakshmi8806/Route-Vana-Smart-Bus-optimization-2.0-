"""Shared pytest fixtures for RouteVana backend unit and integration tests."""

from __future__ import annotations

from typing import Dict, Generator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.config import Settings
from app.core.database import get_db
from app.core.exceptions import AuthenticationError
from app.core.security import FirebaseTokenClaims, get_token_verifier
from app.main import create_app
from app.models import Base

TEST_TOKENS: Dict[str, FirebaseTokenClaims] = {
    "passenger-token": FirebaseTokenClaims(
        uid="fb-passenger-1",
        email="commuter1@routevana.example",
        phone_number=None,
        full_name="Asha Commuter",
        sign_in_provider="password",
        email_verified=True,
    ),
    "passenger-google-token": FirebaseTokenClaims(
        uid="fb-passenger-google",
        email="googleuser@routevana.example",
        phone_number=None,
        full_name="Google Commuter",
        sign_in_provider="google.com",
        email_verified=True,
    ),
    "passenger-phone-token": FirebaseTokenClaims(
        uid="fb-passenger-phone",
        email=None,
        phone_number="+15550109999",
        full_name=None,
        sign_in_provider="phone",
        email_verified=False,
    ),
    "driver-token": FirebaseTokenClaims(
        uid="fb-driver-1",
        email="driver1@routevana.example",
        phone_number=None,
        full_name="Sam Driver",
        sign_in_provider="password",
        email_verified=True,
        role_claim="driver",
    ),
    "operator-token": FirebaseTokenClaims(
        uid="fb-operator-1",
        email="operator1@routevana.example",
        phone_number=None,
        full_name="Metro Transit Ops",
        sign_in_provider="password",
        email_verified=True,
        role_claim="operator",
    ),
    "admin-token": FirebaseTokenClaims(
        uid="fb-admin-1",
        email="admin@routevana.example",
        phone_number=None,
        full_name="City Mobility Admin",
        sign_in_provider="password",
        email_verified=True,
        role_claim="admin",
    ),
}


def fake_verify_token(token: str) -> FirebaseTokenClaims:
    if token == "expired-token":
        raise AuthenticationError("Authentication token has expired.", code="TOKEN_EXPIRED")
    claims = TEST_TOKENS.get(token)
    if claims is None:
        raise AuthenticationError("Invalid authentication token.", code="TOKEN_INVALID")
    return claims


@pytest.fixture()
def db_session() -> Generator[Session, None, None]:
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    @event.listens_for(engine, "connect")
    def _enable_sqlite_fks(dbapi_conn, _conn_record):
        cursor = dbapi_conn.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    Base.metadata.create_all(bind=engine)
    TestingSession = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)
    session = TestingSession()
    try:
        yield session
    finally:
        session.close()
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


@pytest.fixture()
def client(db_session: Session) -> Generator[TestClient, None, None]:
    test_settings = Settings(
        APP_ENV="test",
        APP_DEBUG=True,
        DATABASE_URL="sqlite:///:memory:",
        QR_SIGNING_SECRET="test-only-signing-secret-1234567890",
        RATE_LIMIT_PER_MINUTE=1000,
    )
    app = create_app(custom_settings=test_settings)

    def _override_db() -> Generator[Session, None, None]:
        yield db_session

    app.dependency_overrides[get_db] = _override_db
    app.dependency_overrides[get_token_verifier] = lambda: fake_verify_token

    with TestClient(app) as test_client:
        yield test_client
