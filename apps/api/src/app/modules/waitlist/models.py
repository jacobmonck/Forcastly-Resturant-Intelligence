"""
Waitlist entries — emails captured from the public marketing landing.

Why not `citext`: the test suite runs SQLite (see
``apps/api/tests/conftest.py``) where Postgres extensions don't exist.
We get the same case-insensitive uniqueness by always lowercasing the
email at the service layer (``WaitlistService.join``) before persist,
and indexing the column with a plain ``unique=True``. The DB only ever
sees one canonical form per address.
"""
from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import DateTime, String
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base
from app.shared.db_types import FlexibleUUID
from app.shared.timestamps import utcnow


class WaitlistEntry(Base):
    __tablename__ = "waitlist_entries"

    id: Mapped[uuid.UUID] = mapped_column(
        FlexibleUUID(), primary_key=True, default=uuid.uuid4
    )
    # Always lowercased + trimmed before insert. 254 = RFC 5321 max email length.
    email: Mapped[str] = mapped_column(
        String(254), nullable=False, unique=True, index=True
    )
    # Which form produced the submission — "hero" or "final_cta". Null is
    # tolerated for forward-compat (e.g., a future "join" page elsewhere).
    source: Mapped[str | None] = mapped_column(String(32), nullable=True)
    # ``document.referrer`` and ``user-agent`` truncated server-side. Both
    # are captured purely for abuse triage; never used for product logic.
    referrer: Mapped[str | None] = mapped_column(String(1024), nullable=True)
    user_agent: Mapped[str | None] = mapped_column(String(512), nullable=True)
    # SHA-256(salt + ip). 64 hex chars. Never store the raw IP.
    ip_hash: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )
