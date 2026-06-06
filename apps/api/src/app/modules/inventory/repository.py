from __future__ import annotations

import uuid
from datetime import date

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.modules.inventory.models import InventorySnapshot


class InventoryRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def create(self, snapshot: InventorySnapshot) -> InventorySnapshot:
        self.db.add(snapshot)
        self.db.flush()
        self.db.refresh(snapshot)
        return snapshot

    def get_latest_by_ingredient(
        self,
        business_id: uuid.UUID,
        location_id: uuid.UUID,
        ingredient_id: uuid.UUID,
        as_of_date: date | None = None,
    ) -> InventorySnapshot | None:
        stmt = select(InventorySnapshot).where(
            InventorySnapshot.business_id == business_id,
            InventorySnapshot.location_id == location_id,
            InventorySnapshot.ingredient_id == ingredient_id,
        )
        if as_of_date:
            stmt = stmt.where(InventorySnapshot.snapshot_date <= as_of_date)
        stmt = stmt.order_by(InventorySnapshot.snapshot_date.desc()).limit(1)
        return self.db.scalar(stmt)

    def get_latest_for_location(
        self,
        business_id: uuid.UUID,
        location_id: uuid.UUID,
        ingredient_ids: list[uuid.UUID],
        as_of_date: date | None = None,
    ) -> dict[uuid.UUID, InventorySnapshot]:
        result: dict[uuid.UUID, InventorySnapshot] = {}
        for ing_id in ingredient_ids:
            snap = self.get_latest_by_ingredient(business_id, location_id, ing_id, as_of_date)
            if snap:
                result[ing_id] = snap
        return result

    def list_by_business(
        self,
        business_id: uuid.UUID,
        location_id: uuid.UUID | None = None,
        offset: int = 0,
        limit: int = 200,
    ) -> tuple[list[InventorySnapshot], int]:
        stmt = select(InventorySnapshot).where(InventorySnapshot.business_id == business_id)
        if location_id:
            stmt = stmt.where(InventorySnapshot.location_id == location_id)
        count = self.db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
        stmt = stmt.order_by(InventorySnapshot.snapshot_date.desc()).offset(offset).limit(limit)
        return list(self.db.scalars(stmt).all()), count
