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

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.modules.waitlist.models import WaitlistEntry


def hash_ip(ip: str | None) -> str:
    """SHA-256(salt + ip). Returns a stable 64-char hex digest.

    Treats ``None`` (no client host on the request) as the literal string
    "unknown" so the digest is still well-formed.
    """
    raw = (ip or "unknown").encode("utf-8")
    salt = get_settings().waitlist_ip_salt.encode("utf-8")
    return hashlib.sha256(salt + raw).hexdigest()


def _normalize_email(email: str) -> str:
    return email.strip().lower()


def _truncate(value: str | None, limit: int) -> str | None:
    if value is None:
        return None
    return value[:limit]


class WaitlistService:
    """One method (`join`) for the public POST endpoint.

    The endpoint always replies ``{"status": "joined"}`` whether the email
    is new or duplicate; this service returns ``None`` when nothing was
    persisted (duplicate or honeypot) so the caller can still respond 200
    without leaking the branch.
    """

    REFERRER_MAX = 1024
    USER_AGENT_MAX = 512

    def __init__(self, db: Session) -> None:
        self.db = db

    def join(
        self,
        *,
        email: str,
        source: str | None,
        referrer: str | None,
        user_agent: str | None,
        ip_address: str | None,
        honeypot: str | None,
    ) -> WaitlistEntry | None:
        """Insert a waitlist entry. Returns the row or None on no-op.

        Race-condition contract: this method does NOT flush — the caller
        commits at the end of the request. Two concurrent requests with the
        same new email can both pass the existence check; the second's
        commit will raise ``sqlalchemy.exc.IntegrityError`` from the unique
        constraint on ``waitlist_entries.email``. Callers MUST catch that,
        roll back, and re-query for the racing row — then still respond 200
        so the endpoint stays anti-enumeration-safe.
        """

        # Honeypot: silently drop. Don't even hash the IP — the row never
        # touches the DB so abuse-signal data isn't useful here.
        if honeypot is not None:
            return None

        normalized = _normalize_email(email)

        # Idempotent: if the row already exists, return it. We do NOT
        # update referrer/source/etc. on duplicate — the first submission
        # wins, so a returning visitor can't overwrite their original
        # attribution.
        existing = self.db.scalar(
            select(WaitlistEntry).where(WaitlistEntry.email == normalized)
        )
        if existing is not None:
            return existing

        entry = WaitlistEntry(
            email=normalized,
            source=source,
            referrer=_truncate(referrer, self.REFERRER_MAX),
            user_agent=_truncate(user_agent, self.USER_AGENT_MAX),
            ip_hash=hash_ip(ip_address),
        )
        self.db.add(entry)
        return entry
