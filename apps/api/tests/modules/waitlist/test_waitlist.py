"""Unit + integration tests for the waitlist module."""
from __future__ import annotations

import pytest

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
