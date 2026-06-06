from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.users.models import Membership, User


class UserService:
    """Read-side helpers for the users/memberships domain.

    Auth is not yet enforced server-side. This service exposes enough surface
    for the frontend `/me` endpoint to populate the business switcher and
    settings screens against a deterministic "current" user.
    """

    def __init__(self, db: Session) -> None:
        self.db = db

    def get_current_user(self, email: str | None = None) -> User | None:
        """Return the user matching ``email`` if provided, otherwise the first user.

        Returns ``None`` when the users table is empty (dev mode without seeds).
        """
        if email:
            stmt = select(User).where(User.email == email)
            return self.db.scalar(stmt)
        stmt = select(User).order_by(User.created_at.asc()).limit(1)
        return self.db.scalar(stmt)

    def list_memberships(self, user_id) -> list[Membership]:  # noqa: ANN001
        stmt = (
            select(Membership)
            .where(Membership.user_id == user_id, Membership.is_active.is_(True))
            .order_by(Membership.created_at.asc())
        )
        return list(self.db.scalars(stmt).all())
