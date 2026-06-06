"""
Waitlist persistence + IP hashing.

Visitors submitting the public waitlist form should not have their raw IP
stored — the address is PII and we never need it raw. Hashing with a
salted SHA-256 gives the same rate-limit / abuse-detection key without
holding the original value. The salt comes from settings so that two
deployments can't be cross-correlated by a leaked hash.
"""
from __future__ import annotations

import hashlib

from app.config import get_settings


def hash_ip(ip: str | None) -> str:
    """SHA-256(salt + ip). Returns a stable 64-char hex digest.

    Treats ``None`` (no client host on the request) as the literal string
    "unknown" so the digest is still well-formed.
    """
    raw = (ip or "unknown").encode("utf-8")
    salt = get_settings().waitlist_ip_salt.encode("utf-8")
    return hashlib.sha256(salt + raw).hexdigest()
