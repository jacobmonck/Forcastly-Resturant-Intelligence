from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, EmailStr, Field


class SupplierCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=255)
    email: EmailStr | None = None
    phone: str | None = None
    contact_name: str | None = None
    order_lead_days: int = 1


class SupplierUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=255)
    email: EmailStr | None = None
    phone: str | None = None
    contact_name: str | None = None
    order_lead_days: int | None = Field(default=None, ge=0)
    is_active: bool | None = None


class SupplierOut(BaseModel):
    model_config = {"from_attributes": True}

    id: uuid.UUID
    business_id: uuid.UUID
    name: str
    email: str | None
    phone: str | None
    contact_name: str | None
    is_active: bool
    order_lead_days: int
    created_at: datetime


class SupplierItemCreate(BaseModel):
    ingredient_id: uuid.UUID
    supplier_sku: str | None = None
    case_size: float = Field(..., gt=0)
    case_unit: str
    price_per_case: float | None = None
    min_order_cases: int = 1
    is_preferred: bool = False


class SupplierItemUpdate(BaseModel):
    supplier_sku: str | None = None
    case_size: float | None = Field(default=None, gt=0)
    case_unit: str | None = None
    price_per_case: float | None = None
    min_order_cases: int | None = Field(default=None, ge=1)
    is_preferred: bool | None = None
    is_active: bool | None = None


class SupplierItemOut(BaseModel):
    model_config = {"from_attributes": True}

    id: uuid.UUID
    supplier_id: uuid.UUID
    ingredient_id: uuid.UUID
    business_id: uuid.UUID
    supplier_sku: str | None
    case_size: float
    case_unit: str
    price_per_case: float | None
    min_order_cases: int
    is_preferred: bool
    is_active: bool
    created_at: datetime
