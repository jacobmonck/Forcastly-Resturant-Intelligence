from __future__ import annotations

import uuid

from sqlalchemy.orm import Session

from app.exceptions import ConflictError, NotFoundError
from app.modules.businesses.models import Business
from app.modules.businesses.repository import BusinessRepository
from app.modules.businesses.schemas import BusinessCreate, BusinessUpdate
from app.modules.users.models import Membership
from app.shared.timestamps import utcnow


class BusinessService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.repo = BusinessRepository(db)

    def create(self, payload: BusinessCreate, owner_user_id: uuid.UUID | None = None) -> Business:
        """Create a business; optionally grant the creator an owner membership.

        ``owner_user_id`` is the user from the JWT session on real requests.
        Tests + scripts can omit it (no membership row is written) but in
        normal API use it should always be supplied so the creator
        actually retains access to their new business.
        """
        existing = self.repo.get_by_slug(payload.slug)
        if existing:
            raise ConflictError(f"A business with slug '{payload.slug}' already exists.")

        business = Business(
            name=payload.name,
            slug=payload.slug,
            email=payload.email,
            phone=payload.phone,
            timezone=payload.timezone,
            vertical=payload.vertical,
        )
        self.repo.create(business)

        if owner_user_id is not None:
            self.db.add(
                Membership(
                    user_id=owner_user_id,
                    business_id=business.id,
                    role="owner",
                    is_active=True,
                )
            )
            self.db.flush()

        return business

    def get(self, business_id: uuid.UUID) -> Business:
        business = self.repo.get_by_id(business_id)
        if not business:
            raise NotFoundError(f"Business {business_id} not found.")
        return business

    def list_all(self, offset: int = 0, limit: int = 50) -> tuple[list[Business], int]:
        return self.repo.list_all(offset=offset, limit=limit)

    def list_for_user(
        self, user_id: uuid.UUID, offset: int = 0, limit: int = 50
    ) -> tuple[list[Business], int]:
        return self.repo.list_for_user(user_id, offset=offset, limit=limit)

    def update(self, business_id: uuid.UUID, payload: BusinessUpdate) -> Business:
        business = self.get(business_id)
        data = payload.model_dump(exclude_unset=True)
        for field, value in data.items():
            setattr(business, field, value)
        business.updated_at = utcnow()
        return self.repo.save(business)
