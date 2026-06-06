"""Unit + integration tests for the waitlist module."""
from __future__ import annotations

import os

# Make sure tests see a known salt before importing the service module.
os.environ.setdefault("WAITLIST_IP_SALT", "test-salt-do-not-use-in-prod")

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
