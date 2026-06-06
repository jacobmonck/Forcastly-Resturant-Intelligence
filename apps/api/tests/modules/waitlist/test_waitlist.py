"""Unit + integration tests for the waitlist module."""
from __future__ import annotations

import uuid

import pytest
from sqlalchemy.exc import IntegrityError

from app.modules.waitlist.models import WaitlistEntry
from app.modules.waitlist.service import WaitlistService, hash_ip


@pytest.fixture
def enable_rate_limit():
    """Flip the global limiter on and reset its in-memory state."""
    from app.shared.rate_limit import get_limiter

    limiter = get_limiter()
    original_enabled = limiter.enabled
    limiter.backend.reset()
    limiter.enabled = True
    try:
        yield limiter
    finally:
        limiter.enabled = original_enabled
        limiter.backend.reset()


def test_hash_ip_is_deterministic_with_same_salt():
    assert hash_ip("203.0.113.4") == hash_ip("203.0.113.4")


def test_hash_ip_changes_with_different_ips():
    assert hash_ip("203.0.113.4") != hash_ip("203.0.113.5")


def test_hash_ip_handles_none_as_unknown():
    # Caller passes through `request.client.host` which may be None.
    assert hash_ip(None) == hash_ip(None)
    assert hash_ip(None) != hash_ip("203.0.113.4")
    # None is documented as equivalent to the literal "unknown" sentinel —
    # pin that so the contract doesn't silently change.
    assert hash_ip(None) == hash_ip("unknown")


def test_waitlist_entry_has_required_fields(db):
    entry = WaitlistEntry(
        email="ada@example.com",
        source="hero",
        referrer=None,
        user_agent=None,
        ip_hash="x" * 64,
    )
    db.add(entry)
    db.flush()
    assert isinstance(entry.id, uuid.UUID)
    assert entry.created_at is not None
    assert entry.email == "ada@example.com"


def test_waitlist_entry_unique_on_email(db):
    db.add(WaitlistEntry(email="dup@example.com", ip_hash="x" * 64))
    db.flush()
    db.add(WaitlistEntry(email="dup@example.com", ip_hash="y" * 64))
    with pytest.raises(IntegrityError):
        db.flush()


def test_join_creates_entry(db):
    svc = WaitlistService(db)
    entry = svc.join(
        email="Sam@Example.com",
        source="hero",
        referrer="https://twitter.com/x",
        user_agent="Mozilla/5.0",
        ip_address="203.0.113.4",
        honeypot=None,
    )
    db.flush()
    assert entry is not None
    # Always lowercased.
    assert entry.email == "sam@example.com"
    assert entry.source == "hero"
    assert entry.referrer == "https://twitter.com/x"
    assert entry.user_agent == "Mozilla/5.0"
    assert entry.ip_hash and len(entry.ip_hash) == 64


def test_join_is_idempotent_on_duplicate_email(db):
    svc = WaitlistService(db)
    first = svc.join(
        email="dupe@example.com", source="hero",
        referrer=None, user_agent=None, ip_address="203.0.113.4",
        honeypot=None,
    )
    db.flush()
    second = svc.join(
        email="DUPE@example.com", source="final_cta",
        referrer=None, user_agent=None, ip_address="203.0.113.5",
        honeypot=None,
    )
    db.flush()
    # Same row — duplicate did not insert.
    assert second is not None
    assert second.id == first.id
    # The first source wins; we never overwrite.
    assert second.source == "hero"
    # And no second row was written.
    assert db.query(WaitlistEntry).count() == 1


def test_join_silently_drops_honeypot(db):
    svc = WaitlistService(db)
    result = svc.join(
        email="bot@example.com", source="hero",
        referrer=None, user_agent=None, ip_address="203.0.113.4",
        honeypot="filled-by-bot",
    )
    db.flush()
    # Returns None (caller still responds 200) but no row was written.
    assert result is None
    assert db.query(WaitlistEntry).count() == 0


def test_join_truncates_long_referrer_and_user_agent(db):
    svc = WaitlistService(db)
    entry = svc.join(
        email="long@example.com",
        source="hero",
        referrer="https://example.com/" + ("a" * 2000),
        user_agent="UA-" + ("b" * 1000),
        ip_address="203.0.113.4",
        honeypot=None,
    )
    db.flush()
    assert entry is not None
    assert len(entry.referrer) == 1024
    assert len(entry.user_agent) == 512


# ---------------------------------------------------------------------------
# Integration tests — require the HTTP router to be wired up.
# ---------------------------------------------------------------------------


def test_post_waitlist_returns_joined(client):
    r = client.post(
        "/api/v1/waitlist",
        json={"email": "new@example.com", "source": "hero"},
    )
    assert r.status_code == 200
    assert r.json() == {"status": "joined"}


def test_post_waitlist_duplicate_still_returns_joined(client):
    client.post("/api/v1/waitlist", json={"email": "x@example.com", "source": "hero"})
    r = client.post(
        "/api/v1/waitlist",
        json={"email": "X@Example.com", "source": "final_cta"},
    )
    assert r.status_code == 200
    assert r.json() == {"status": "joined"}


def test_post_waitlist_rejects_bad_email(client):
    r = client.post("/api/v1/waitlist", json={"email": "not-an-email"})
    assert r.status_code == 422


def test_post_waitlist_honeypot_returns_joined_no_row(client, db):
    r = client.post(
        "/api/v1/waitlist",
        json={
            "email": "bot@example.com",
            "source": "hero",
            "company_phone": "filled-by-bot",
        },
    )
    assert r.status_code == 200
    assert r.json() == {"status": "joined"}
    assert db.query(WaitlistEntry).filter_by(email="bot@example.com").count() == 0


def test_post_waitlist_captures_headers_not_body(client, db):
    # Client sends conflicting fields in the body; the endpoint must
    # ignore them and read from headers.
    r = client.post(
        "/api/v1/waitlist",
        json={
            "email": "headers@example.com",
            "source": "hero",
            # Attacker tries to spoof — these aren't on the Pydantic schema
            # so they'll be ignored by validation, but document the intent.
            "referrer": "https://attacker.example/spoofed",
            "user_agent": "spoofed-agent",
            "ip_address": "1.2.3.4",
        },
        headers={"User-Agent": "RealClient/1.0", "Referer": "https://real.example/"},
    )
    assert r.status_code == 200
    entry = db.query(WaitlistEntry).filter_by(email="headers@example.com").one()
    assert entry.user_agent == "RealClient/1.0"
    assert entry.referrer == "https://real.example/"


def test_post_waitlist_rate_limit(client, enable_rate_limit):
    # 5 per IP per hour — the 6th submission from the same IP must 429.
    for i in range(5):
        r = client.post(
            "/api/v1/waitlist", json={"email": f"u{i}@example.com"},
        )
        assert r.status_code == 200, r.text
    r = client.post("/api/v1/waitlist", json={"email": "u5@example.com"})
    assert r.status_code == 429


def test_post_waitlist_handles_concurrent_duplicate(client, db, monkeypatch):
    """Simulate the SELECT-then-INSERT race: two requests both see no
    existing row, both try to insert; the second's commit raises
    IntegrityError. The router must catch it, rollback, and still
    return 200 with the anti-enumeration response."""
    from sqlalchemy.exc import IntegrityError

    # Submit once so the row exists.
    r1 = client.post("/api/v1/waitlist", json={"email": "race@example.com"})
    assert r1.status_code == 200

    # Now force the service to skip the existence check (simulating the
    # race window where SELECT returned None for both requests). We do
    # this by patching the service to always insert. The unique
    # constraint will raise IntegrityError at commit time — the router
    # must catch it.
    from app.modules.waitlist import service as waitlist_service

    original_join = waitlist_service.WaitlistService.join

    def racing_join(self, **kwargs):
        # Force the duplicate-insert path: skip the lookup, just add.
        if kwargs.get("honeypot") is not None:
            return None
        normalized = kwargs["email"].strip().lower()
        entry = waitlist_service.WaitlistEntry(
            email=normalized,
            source=kwargs.get("source"),
            referrer=None,
            user_agent=None,
            ip_hash=waitlist_service.hash_ip(kwargs.get("ip_address")),
        )
        self.db.add(entry)
        return entry

    monkeypatch.setattr(waitlist_service.WaitlistService, "join", racing_join)

    r2 = client.post("/api/v1/waitlist", json={"email": "race@example.com"})
    # Race-handled at the router → still 200 + same body.
    assert r2.status_code == 200, r2.text
    assert r2.json() == {"status": "joined"}

    # Only one row exists — the duplicate didn't sneak in.
    assert db.query(WaitlistEntry).filter_by(email="race@example.com").count() == 1
