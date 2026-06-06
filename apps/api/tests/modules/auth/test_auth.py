"""End-to-end auth flow tests — register, login, token-gated requests,
membership enforcement, and the auto-membership grant on business create.

These exercise the *real* dependencies (no override of ``get_current_user``
or ``require_business_access``) by issuing a fresh JWT through the public
``/auth/login`` endpoint and putting it in the ``Authorization`` header.
"""

from __future__ import annotations

import uuid

import pytest
from fastapi.testclient import TestClient

from app.database import get_db
from app.main import create_app


@pytest.fixture
def unauth_client(db) -> TestClient:
    """A client with NO dependency overrides — the real auth pipeline runs."""
    application = create_app()
    application.dependency_overrides[get_db] = lambda: db
    return TestClient(application, raise_server_exceptions=True)


def _register(client: TestClient, email: str, password: str = "password123") -> dict:
    resp = client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": password, "full_name": "Tester"},
    )
    assert resp.status_code == 201, resp.text
    return resp.json()


def test_register_returns_token_and_user(unauth_client):
    body = _register(unauth_client, "alice@example.com")
    assert body["access_token"]
    assert body["token_type"] == "bearer"
    assert body["user"]["email"] == "alice@example.com"
    assert body["memberships"] == []


def test_register_rejects_duplicate_email(unauth_client):
    _register(unauth_client, "dup@example.com")
    resp = unauth_client.post(
        "/api/v1/auth/register",
        json={"email": "dup@example.com", "password": "password123"},
    )
    assert resp.status_code == 409
    # The response must NOT confirm that the email is already registered —
    # that lets an attacker enumerate the user base. See the audit
    # finding H3.
    body = resp.json()
    message = body.get("error", {}).get("message", "").lower()
    assert "already exists" not in message
    assert "registered" not in message


def test_register_rejects_short_password(unauth_client):
    resp = unauth_client.post(
        "/api/v1/auth/register",
        json={"email": "short@example.com", "password": "abc"},
    )
    # Pydantic min_length=8 violation → 422.
    assert resp.status_code == 422


def test_login_with_wrong_password_returns_401(unauth_client):
    _register(unauth_client, "bob@example.com", password="password123")
    resp = unauth_client.post(
        "/api/v1/auth/login",
        json={"email": "bob@example.com", "password": "wrong-password"},
    )
    assert resp.status_code == 401


def test_login_with_unknown_email_returns_401(unauth_client):
    resp = unauth_client.post(
        "/api/v1/auth/login",
        json={"email": "ghost@example.com", "password": "password123"},
    )
    assert resp.status_code == 401


def test_protected_endpoint_requires_token(unauth_client):
    resp = unauth_client.get("/api/v1/me")
    assert resp.status_code == 401


def test_me_returns_authenticated_user(unauth_client):
    body = _register(unauth_client, "me@example.com")
    token = body["access_token"]
    resp = unauth_client.get(
        "/api/v1/me", headers={"Authorization": f"Bearer {token}"}
    )
    assert resp.status_code == 200
    me = resp.json()
    assert me["user"]["email"] == "me@example.com"


def test_invalid_token_rejected(unauth_client):
    resp = unauth_client.get(
        "/api/v1/me", headers={"Authorization": "Bearer not-a-jwt"}
    )
    assert resp.status_code == 401


def test_business_create_grants_owner_membership(unauth_client):
    body = _register(unauth_client, "owner@example.com")
    token = body["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    created = unauth_client.post(
        "/api/v1/businesses",
        json={"name": "Owner Co", "slug": f"owner-co-{uuid.uuid4().hex[:6]}"},
        headers=headers,
    )
    assert created.status_code == 201, created.text
    business_id = created.json()["id"]

    me = unauth_client.get("/api/v1/me", headers=headers).json()
    membership_business_ids = {m["business_id"] for m in me["memberships"]}
    assert business_id in membership_business_ids

    # Owner can read their own business.
    got = unauth_client.get(f"/api/v1/businesses/{business_id}", headers=headers)
    assert got.status_code == 200


def test_other_user_cannot_access_someone_elses_business(unauth_client):
    owner_token = _register(unauth_client, "owner2@example.com")["access_token"]
    other_token = _register(unauth_client, "other@example.com")["access_token"]

    created = unauth_client.post(
        "/api/v1/businesses",
        json={"name": "Private Co", "slug": f"private-co-{uuid.uuid4().hex[:6]}"},
        headers={"Authorization": f"Bearer {owner_token}"},
    )
    business_id = created.json()["id"]

    # Other user shouldn't see the business at all in their list.
    listing = unauth_client.get(
        "/api/v1/businesses",
        headers={"Authorization": f"Bearer {other_token}"},
    ).json()
    visible_ids = {b["id"] for b in listing["items"]}
    assert business_id not in visible_ids

    # And shouldn't be able to fetch it directly.
    direct = unauth_client.get(
        f"/api/v1/businesses/{business_id}",
        headers={"Authorization": f"Bearer {other_token}"},
    )
    assert direct.status_code == 403


def test_secret_key_default_blocks_production_startup(monkeypatch):
    """``create_app`` must refuse to boot in staging/production with the
    default development signing key. Regression for the audit finding
    that anyone reading the codebase could forge JWTs in a misconfigured
    deploy.
    """
    from app.config import get_settings
    from app.main import create_app

    get_settings.cache_clear()
    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.setenv("SECRET_KEY", "change-me")

    try:
        with pytest.raises(RuntimeError, match="SECRET_KEY"):
            create_app()
    finally:
        get_settings.cache_clear()


def test_default_s3_secret_blocks_production_startup(monkeypatch):
    """``create_app`` must also refuse to boot in prod with the default
    SeaweedFS dev credential — leaking that to prod would let anyone with
    the published default key read every business's persisted model
    bundles from object storage.
    """
    from app.config import get_settings
    from app.main import create_app

    get_settings.cache_clear()
    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.setenv("SECRET_KEY", "a-real-secret-of-sufficient-length")
    monkeypatch.setenv("S3_SECRET_KEY", "seaweed-dev-secret")

    try:
        with pytest.raises(RuntimeError, match="S3_SECRET_KEY"):
            create_app()
    finally:
        get_settings.cache_clear()


def test_secret_key_override_allows_production_startup(monkeypatch):
    """Same code path with a real key set → app boots cleanly."""
    from app.config import get_settings
    from app.main import create_app

    get_settings.cache_clear()
    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.setenv("SECRET_KEY", "a-real-secret-of-sufficient-length")
    monkeypatch.setenv("S3_SECRET_KEY", "a-real-s3-secret-value")

    try:
        create_app()  # must not raise
    finally:
        get_settings.cache_clear()


def test_business_list_scoped_to_user_memberships(unauth_client):
    a_token = _register(unauth_client, "a@example.com")["access_token"]
    b_token = _register(unauth_client, "b@example.com")["access_token"]

    unauth_client.post(
        "/api/v1/businesses",
        json={"name": "A's biz", "slug": f"as-biz-{uuid.uuid4().hex[:6]}"},
        headers={"Authorization": f"Bearer {a_token}"},
    )
    unauth_client.post(
        "/api/v1/businesses",
        json={"name": "B's biz", "slug": f"bs-biz-{uuid.uuid4().hex[:6]}"},
        headers={"Authorization": f"Bearer {b_token}"},
    )

    a_list = unauth_client.get(
        "/api/v1/businesses", headers={"Authorization": f"Bearer {a_token}"}
    ).json()
    b_list = unauth_client.get(
        "/api/v1/businesses", headers={"Authorization": f"Bearer {b_token}"}
    ).json()

    assert {b["name"] for b in a_list["items"]} == {"A's biz"}
    assert {b["name"] for b in b_list["items"]} == {"B's biz"}
