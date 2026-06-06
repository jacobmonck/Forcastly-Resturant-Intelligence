from __future__ import annotations

import uuid
from datetime import date, datetime

from pydantic import BaseModel


class OrderRecommendationCreate(BaseModel):
    forecast_job_id: uuid.UUID
    location_id: uuid.UUID
    delivery_date: date | None = None


class SupplierOrderLineOut(BaseModel):
    model_config = {"from_attributes": True}

    id: uuid.UUID
    ingredient_id: uuid.UUID
    supplier_item_id: uuid.UUID
    cases_to_order: int
    case_size: float
    case_unit: str
    total_units: float
    price_per_case: float | None
    line_total: float | None
    reason: str | None


class SupplierOrderOut(BaseModel):
    model_config = {"from_attributes": True}

    id: uuid.UUID
    business_id: uuid.UUID
    recommendation_id: uuid.UUID
    supplier_id: uuid.UUID
    location_id: uuid.UUID
    status: str
    total_amount: float | None
    approved_at: datetime | None
    email_sent_at: datetime | None
    lines: list[SupplierOrderLineOut] = []
    created_at: datetime


class OrderRecommendationOut(BaseModel):
    model_config = {"from_attributes": True}

    id: uuid.UUID
    business_id: uuid.UUID
    forecast_job_id: uuid.UUID
    location_id: uuid.UUID
    status: str
    recommendation_date: date
    delivery_date: date | None
    supplier_orders: list[SupplierOrderOut] = []
    created_at: datetime
