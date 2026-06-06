from __future__ import annotations

import uuid

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.modules.businesses.models import Business
from app.modules.users.models import Membership


class BusinessRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def get_by_id(self, business_id: uuid.UUID) -> Business | None:
        return self.db.get(Business, business_id)

    def get_by_slug(self, slug: str) -> Business | None:
        stmt = select(Business).where(Business.slug == slug)
        return self.db.scalar(stmt)

    def list_all(self, offset: int = 0, limit: int = 50) -> tuple[list[Business], int]:
        total = self.db.scalar(select(func.count()).select_from(Business)) or 0
        stmt = select(Business).offset(offset).limit(limit).order_by(Business.created_at.desc())
        items = list(self.db.scalars(stmt).all())
        return items, total

    def list_for_user(
        self,
        user_id: uuid.UUID,
        offset: int = 0,
        limit: int = 50,
    ) -> tuple[list[Business], int]:
        """Businesses the user has an active membership for, newest first."""
        base = (
            select(Business)
            .join(Membership, Membership.business_id == Business.id)
            .where(Membership.user_id == user_id, Membership.is_active.is_(True))
        )
        total = self.db.scalar(
            select(func.count()).select_from(base.subquery())
        ) or 0
        items = list(
            self.db.scalars(
                base.order_by(Business.created_at.desc()).offset(offset).limit(limit)
            ).all()
        )
        return items, total

    def create(self, business: Business) -> Business:
        self.db.add(business)
        self.db.flush()
        self.db.refresh(business)
        return business

    def save(self, business: Business) -> Business:
        self.db.flush()
        self.db.refresh(business)
        return business
