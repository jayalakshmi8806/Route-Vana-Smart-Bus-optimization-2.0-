"""Tests for health endpoint, configuration guards, error envelope, and rate limiting."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.core.database import get_db
from app.core.exceptions import ServiceUnavailableError
from app.core.security import verify_firebase_id_token
from app.main import create_app


def test_health_check_returns_ok(client: TestClient) -> None:
    response = client.get("/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["app"] == "RouteVana"
    assert body["environment"] == "test"
    assert body["database"] == "ok"
    assert "X-Request-ID" in response.headers


def test_request_id_is_propagated(client: TestClient) -> None:
    response = client.get("/health", headers={"X-Request-ID": "trace-abc-123"})
    assert response.status_code == 200
    assert response.headers["X-Request-ID"] == "trace-abc-123"


def test_production_config_rejects_unsafe_defaults() -> None:
    unsafe_secret_settings = Settings(
        APP_ENV="production",
        DATABASE_URL="postgresql+psycopg://u:p@localhost:5432/routevana",
        QR_SIGNING_SECRET="dev-only-insecure-secret-change-me",
    )
    with pytest.raises(RuntimeError, match="QR_SIGNING_SECRET"):
        unsafe_secret_settings.assert_production_safety()

    unsafe_db_settings = Settings(
        APP_ENV="production",
        DATABASE_URL="sqlite:///./local.db",
        QR_SIGNING_SECRET="strong-random-production-secret-value-xyz",
    )
    with pytest.raises(RuntimeError, match="SQLite"):
        unsafe_db_settings.assert_production_safety()


def test_unconfigured_firebase_raises_service_unavailable() -> None:
    unconfigured = Settings(APP_ENV="test", FIREBASE_PROJECT_ID="", FIREBASE_CREDENTIALS_PATH="")
    with pytest.raises(ServiceUnavailableError) as exc_info:
        verify_firebase_id_token("dummy-token", unconfigured)
    assert exc_info.value.code == "AUTH_PROVIDER_NOT_CONFIGURED"


def test_rate_limiter_enforces_limit(db_session) -> None:
    limited_settings = Settings(
        APP_ENV="test",
        DATABASE_URL="sqlite:///:memory:",
        QR_SIGNING_SECRET="test-secret-123",
        RATE_LIMIT_PER_MINUTE=3,
    )
    app = create_app(custom_settings=limited_settings)
    app.dependency_overrides[get_db] = lambda: iter([db_session])

    with TestClient(app) as limited_client:
        for _ in range(3):
            res = limited_client.get("/api/v1/users/me")
            assert res.status_code == 401
        blocked = limited_client.get("/api/v1/users/me")
        assert blocked.status_code == 429
        payload = blocked.json()
        assert payload["error"]["code"] == "RATE_LIMIT_EXCEEDED"
        assert "request_id" in payload
