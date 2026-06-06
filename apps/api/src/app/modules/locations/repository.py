from __future__ import annotations

import uuid

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.modules.locations.models import Location


class LocationRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def get_by_id(self, location_id: uuid.UUID, business_id: uuid.UUID) -> Location | None:
        stmt = select(Location).where(
            Location.id == location_id, Location.business_id == business_id
        )
        return self.db.scalar(stmt)

    def list_by_business(
        self, business_id: uuid.UUID, offset: int = 0, limit: int = 50
    ) -> tuple[list[Location], int]:
        count = (
            self.db.scalar(
                select(func.count())
                .select_from(Location)
                .where(Location.business_id == business_id)
            )
            or 0
        )
        stmt = (
            select(Location)
            .where(Location.business_id == business_id)
            .order_by(Location.name)
            .offset(offset)
            .limit(limit)
        )
        return list(self.db.scalars(stmt).all()), count

    def get_all_active_by_business(self, business_id: uuid.UUID) -> list[Location]:
        stmt = select(Location).where(
            Location.business_id == business_id, Location.is_active.is_(True)
        )
        return list(self.db.scalars(stmt).all())

    def get_by_ids(self, location_ids: list[uuid.UUID], business_id: uuid.UUID) -> list[Location]:
        stmt = select(Location).where(
            Location.id.in_(location_ids), Location.business_id == business_id
        )
        return list(self.db.scalars(stmt).all())

    def create(self, location: Location) -> Location:
        self.db.add(location)
        self.db.flush()
        self.db.refresh(location)
        return location

    def save(self, location: Location) -> Location:
        self.db.flush()
        self.db.refresh(location)
        return location
