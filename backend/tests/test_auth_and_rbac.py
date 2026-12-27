"""Integration tests for Firebase Auth synchronization and RBAC authorization."""

from __future__ import annotations

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models.user import Passenger, User


def test_unauthenticated_requests_return_401_envelope(client: TestClient) -> None:
    res = client.get("/api/v1/users/me")
    assert res.status_code == 401
    body = res.json()
    assert body["error"]["code"] == "MISSING_BEARER_TOKEN"
    assert "request_id" in body


def test_expired_and_invalid_tokens_rejected(client: TestClient) -> None:
    expired = client.post("/api/v1/auth/session", headers={"Authorization": "Bearer expired-token"})
    assert expired.status_code == 401
    assert expired.json()["error"]["code"] == "TOKEN_EXPIRED"

    invalid = client.post("/api/v1/auth/session", headers={"Authorization": "Bearer unknown-token"})
    assert invalid.status_code == 401
    assert invalid.json()["error"]["code"] == "TOKEN_INVALID"


def test_auth_session_provisions_passenger_for_email_google_and_phone(client: TestClient, db_session: Session) -> None:
    for token, expected_provider in [
        ("passenger-token", "password"),
        ("passenger-google-token", "google.com"),
        ("passenger-phone-token", "phone"),
    ]:
        res = client.post("/api/v1/auth/session", headers={"Authorization": f"Bearer {token}"})
        assert res.status_code == 200
        data = res.json()
        assert data["authenticated"] is True
        assert data["user"]["role"] == "passenger"
        assert data["user"]["auth_provider"] == expected_provider

    assert db_session.query(User).count() == 3
    assert db_session.query(Passenger).count() == 3


def test_passenger_can_read_and_update_own_profile(client: TestClient) -> None:
    headers = {"Authorization": "Bearer passenger-token"}
    me = client.get("/api/v1/users/me", headers=headers)
    assert me.status_code == 200
    assert me.json()["full_name"] == "Asha Commuter"

    updated = client.patch(
        "/api/v1/users/me",
        headers=headers,
        json={
            "full_name": "Asha Patel",
            "preferred_language": "en-IN",
            "accessibility_needs": "step_free",
        },
    )
    assert updated.status_code == 200
    assert updated.json()["full_name"] == "Asha Patel"


def test_profile_update_validation_rejects_short_name(client: TestClient) -> None:
    res = client.patch(
        "/api/v1/users/me",
        headers={"Authorization": "Bearer passenger-token"},
        json={"full_name": "A"},
    )
    assert res.status_code == 422
    assert res.json()["error"]["code"] == "VALIDATION_ERROR"


def test_disabled_user_is_blocked(client: TestClient, db_session: Session) -> None:
    headers = {"Authorization": "Bearer passenger-token"}
    res = client.post("/api/v1/auth/session", headers=headers)
    user_id = res.json()["user"]["id"]

    user = db_session.query(User).filter(User.id == user_id).first()
    assert user is not None
    user.is_active = False
    db_session.commit()

    blocked = client.get("/api/v1/users/me", headers=headers)
    assert blocked.status_code == 403
    assert blocked.json()["error"]["code"] == "USER_DISABLED"


def test_rbac_restricts_admin_endpoints_and_allows_role_promotion(client: TestClient) -> None:
    passenger_res = client.post("/api/v1/auth/session", headers={"Authorization": "Bearer passenger-token"})
    passenger_id = passenger_res.json()["user"]["id"]

    for non_admin in ["passenger-token", "driver-token", "operator-token"]:
        list_res = client.get("/api/v1/users", headers={"Authorization": f"Bearer {non_admin}"})
        assert list_res.status_code == 403
        assert list_res.json()["error"]["code"] == "INSUFFICIENT_ROLE"

        promote_res = client.post(
            f"/api/v1/users/{passenger_id}/role",
            headers={"Authorization": f"Bearer {non_admin}"},
            json={"role": "admin"},
        )
        assert promote_res.status_code == 403

    admin_headers = {"Authorization": "Bearer admin-token"}
    users_res = client.get("/api/v1/users", headers=admin_headers)
    assert users_res.status_code == 200
    assert len(users_res.json()) >= 4

    missing_meta = client.post(
        f"/api/v1/users/{passenger_id}/role",
        headers=admin_headers,
        json={"role": "operator"},
    )
    assert missing_meta.status_code == 409
    assert missing_meta.json()["error"]["code"] == "MISSING_OPERATOR_METADATA"

    promoted = client.post(
        f"/api/v1/users/{passenger_id}/role",
        headers=admin_headers,
        json={
            "role": "operator",
            "agency_name": "GreenCity Transit",
            "license_number": "OP-2026-01",
        },
    )
    assert promoted.status_code == 200
    assert promoted.json()["role"] == "operator"

    not_found = client.post(
        "/api/v1/users/non-existent-id/role",
        headers=admin_headers,
        json={"role": "admin"},
    )
    assert not_found.status_code == 404
    assert not_found.json()["error"]["code"] == "USER_NOT_FOUND"
