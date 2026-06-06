"""Tests for the in-process rate-limit backend used in non-prod environments,
plus an end-to-end check that ``/auth/login`` returns 429 once the limit is
exceeded.

The limiter is disabled by default in ``app_env=test`` so the rest of the
suite isn't accidentally rate-limited. These tests opt in via the
``enable_rate_limit`` fixture.
"""

from __future__ import annotations

import uuid

import pytest
from fastapi.testclient import TestClient

from app.database import get_db
from app.main import create_app
from app.shared.rate_limit import InMemoryBackend, RateLimiter, get_limiter


@pytest.fixture
def enable_rate_limit():
    """Flip the global limiter on and reset its in-memory state.

    Yields the limiter so individual tests can inspect counters if they
    need to. Restores the disabled state after the test so other tests
    don't see leftover counters or accidental limits.
    """
    limiter = get_limiter()
    original_enabled = limiter.enabled
    limiter.backend.reset()
    limiter.enabled = True
    try:
        yield limiter
    finally:
        limiter.enabled = original_enabled
        limiter.backend.reset()


def test_in_memory_backend_allows_under_limit():
    backend = InMemoryBackend()
    for _ in range(5):
        assert backend.consume("scope", "key", limit=5, window_seconds=60)


def test_in_memory_backend_blocks_over_limit():
    backend = InMemoryBackend()
    for _ in range(5):
        backend.consume("scope", "key", limit=5, window_seconds=60)
    assert not backend.consume("scope", "key", limit=5, window_seconds=60)


def test_in_memory_backend_resets_after_window():
    backend = InMemoryBackend()
    # Window of 0 seconds means every consume starts a fresh window.
    for _ in range(10):
        assert backend.consume("scope", "key", limit=1, window_seconds=0)


def test_in_memory_backend_separate_keys():
    backend = InMemoryBackend()
    for _ in range(5):
        backend.consume("scope", "alice", limit=5, window_seconds=60)
    # alice exhausted; bob untouched.
    assert not backend.consume("scope", "alice", limit=5, window_seconds=60)
    assert backend.consume("scope", "bob", limit=5, window_seconds=60)


def test_disabled_limiter_always_allows():
    limiter = RateLimiter(backend=InMemoryBackend(), enabled=False)
    for _ in range(100):
        assert limiter.consume("scope", "key", limit=1, window_seconds=60)


def test_login_returns_429_after_per_ip_limit(db, enable_rate_limit):
    """Eleventh login attempt from the same IP within 5 minutes is rejected
    before bcrypt even runs, with status 429.

    We spread attempts across different emails so the per-email bucket
    doesn't trip first — the goal is to drive the per-IP cap.
    """
    application = create_app()
    application.dependency_overrides[get_db] = lambda: db
    client = TestClient(application, raise_server_exceptions=True)

    statuses = []
    for i in range(12):
        resp = client.post(
            "/api/v1/auth/login",
            json={"email": f"ghost-{i}-{uuid.uuid4().hex[:6]}@example.com", "password": "wrong"},
        )
        statuses.append(resp.status_code)

    # First 10 should be 401 (unknown user); the 11th and 12th hit the
    # IP rate-limit and return 429.
    assert statuses[:10] == [401] * 10
    assert statuses[10] == 429
    assert statuses[11] == 429


def test_login_returns_429_after_per_email_limit(db, enable_rate_limit):
    """Sixth login attempt against the same email gets 429 even from
    different IPs (in our test we only have one IP, but the bucket key
    is the email, not the network)."""
    application = create_app()
    application.dependency_overrides[get_db] = lambda: db
    client = TestClient(application, raise_server_exceptions=True)

    statuses = []
    for _ in range(7):
        resp = client.post(
            "/api/v1/auth/login",
            json={"email": "target@example.com", "password": "wrong"},
        )
        statuses.append(resp.status_code)

    assert statuses[:5] == [401] * 5
    assert statuses[5] == 429
