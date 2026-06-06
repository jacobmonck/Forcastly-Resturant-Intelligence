"""Unit + integration tests for the waitlist module."""
from __future__ import annotations

import uuid

import pytest
from sqlalchemy.exc import IntegrityError

from app.modules.waitlist.models import WaitlistEntry
from app.modules.waitlist.service import hash_ip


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
