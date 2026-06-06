"""Unit + integration tests for the waitlist module."""
from __future__ import annotations

import uuid

import pytest
from sqlalchemy.exc import IntegrityError

from app.modules.waitlist.models import WaitlistEntry
from app.modules.waitlist.service import WaitlistService, hash_ip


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
