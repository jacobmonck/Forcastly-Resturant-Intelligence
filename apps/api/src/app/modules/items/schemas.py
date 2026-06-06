from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, Field


class ItemCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=255)
    sku: str | None = None
    external_ref: str | None = None
    category: str | None = None
    unit: str = "each"
    price: float | None = None
    is_forecastable: bool = True
    location_ids: list[uuid.UUID] | None = None


class ItemUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=255)
    sku: str | None = None
    category: str | None = None
    price: float | None = None
    is_active: bool | None = None
    is_forecastable: bool | None = None


class ItemOut(BaseModel):
    model_config = {"from_attributes": True}

    id: uuid.UUID
    business_id: uuid.UUID
    name: str
    sku: str | None
    external_ref: str | None
    category: str | None
    unit: str
    price: float | None
    is_active: bool
    is_forecastable: bool
    created_at: datetime
    updated_at: datetime
