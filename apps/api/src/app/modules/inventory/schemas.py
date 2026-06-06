from __future__ import annotations

import uuid
from datetime import date, datetime

from pydantic import BaseModel, Field


class InventorySnapshotCreate(BaseModel):
    location_id: uuid.UUID
    ingredient_id: uuid.UUID
    snapshot_date: date
    quantity_on_hand: float = Field(..., ge=0)
    unit: str
    notes: str | None = None


class InventorySnapshotOut(BaseModel):
    model_config = {"from_attributes": True}

    id: uuid.UUID
    business_id: uuid.UUID
    location_id: uuid.UUID
    ingredient_id: uuid.UUID
    snapshot_date: date
    quantity_on_hand: float
    unit: str
    notes: str | None
    created_at: datetime
