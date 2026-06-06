from __future__ import annotations

import uuid
from datetime import date, datetime

from pydantic import BaseModel


class ForecastJobSummary(BaseModel):
    id: uuid.UUID
    status: str
    horizon_days: int
    forecast_start_date: date | None
    forecast_end_date: date | None
    completed_at: datetime | None
    queued_at: datetime


class JobStatusCounts(BaseModel):
    queued: int = 0
    running: int = 0
    completed: int = 0
    failed: int = 0


class DemandForecastPoint(BaseModel):
    date: date
    expected_units: float
    low_units: float
    high_units: float


class TopRiskItem(BaseModel):
    item_id: uuid.UUID
    location_id: uuid.UUID
    item_name: str | None = None
    expected_units: float
    high_units: float
    low_units: float
    uncertainty: float


class IntegrationHealth(BaseModel):
    pos_connected: bool
    pos_last_sync_at: datetime | None
    pos_recent_failures: int
    weather_provider: str
    weather_locations_with_coverage: int
    weather_locations_missing_coordinates: int
    email_provider: str
    email_configured: bool
    email_recent_failures: int


class NotificationSummary(BaseModel):
    id: uuid.UUID
    kind: str
    title: str
    body: str | None
    is_read: bool
    reference_type: str | None
    reference_id: str | None
    created_at: datetime


class PendingSupplierOrderSummary(BaseModel):
    id: uuid.UUID
    supplier_id: uuid.UUID
    location_id: uuid.UUID
    status: str
    total_amount: float | None
    created_at: datetime


class DashboardSummaryOut(BaseModel):
    business_id: uuid.UUID
    generated_at: datetime
    latest_forecast: ForecastJobSummary | None = None
    forecast_job_counts: JobStatusCounts = JobStatusCounts()
    upcoming_demand: list[DemandForecastPoint] = []
    top_high_demand_items: list[TopRiskItem] = []
    stockout_risk_count: int = 0
    waste_risk_count: int = 0
    pending_supplier_orders: list[PendingSupplierOrderSummary] = []
    pending_supplier_order_count: int = 0
    unread_notification_count: int = 0
    recent_notifications: list[NotificationSummary] = []
    integrations: IntegrationHealth
