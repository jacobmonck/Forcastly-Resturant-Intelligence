from __future__ import annotations

import uuid

from sqlalchemy.orm import Session

from app.modules.inventory.models import InventorySnapshot
from app.modules.inventory.repository import InventoryRepository
from app.modules.inventory.schemas import InventorySnapshotCreate


class InventoryService:
    def __init__(self, db: Session) -> None:
        self.repo = InventoryRepository(db)

    def record_snapshot(
        self,
        business_id: uuid.UUID,
        payload: InventorySnapshotCreate,
    ) -> InventorySnapshot:
        snap = InventorySnapshot(
            business_id=business_id,
            location_id=payload.location_id,
            ingredient_id=payload.ingredient_id,
            snapshot_date=payload.snapshot_date,
            quantity_on_hand=payload.quantity_on_hand,
            unit=payload.unit,
            notes=payload.notes,
        )
        return self.repo.create(snap)

    def list_by_business(
        self,
        business_id: uuid.UUID,
        location_id: uuid.UUID | None = None,
        offset: int = 0,
        limit: int = 200,
    ) -> tuple[list[InventorySnapshot], int]:
        return self.repo.list_by_business(
            business_id, location_id=location_id, offset=offset, limit=limit
        )
