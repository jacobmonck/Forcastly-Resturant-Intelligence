"""
Business invite tokens.

The plaintext code is shown to the inviter *once* at creation time and
never persisted; only its SHA-256 digest lives in the database. Redeems
hash the user-supplied code and match against ``code_hash``, so a stolen
database read can't be used to join arbitrary businesses.

(Membership itself lives in ``app.modules.users.models`` since users own
the relationship — only the invite token is new.)
"""

from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base
from app.shared.db_types import FlexibleUUID
from app.shared.timestamps import utcnow


class BusinessInvite(Base):
    __tablename__ = "business_invites"

    id: Mapped[uuid.UUID] = mapped_column(FlexibleUUID(), primary_key=True, default=uuid.uuid4)
    business_id: Mapped[uuid.UUID] = mapped_column(
        FlexibleUUID(),
        ForeignKey("businesses.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    # SHA-256 of the plaintext code. 64 hex chars; uniqueness is enforced
    # so we can look the code up directly by digest.
    code_hash: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    role: Mapped[str] = mapped_column(String(20), nullable=False, default="member")
    created_by_user_id: Mapped[uuid.UUID] = mapped_column(
        FlexibleUUID(),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    max_uses: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    uses_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    is_revoked: Mapped[bool] = mapped_column(
        Boolean, default=False, server_default="false", nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )
