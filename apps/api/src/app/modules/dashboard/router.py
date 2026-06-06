from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.database import get_db
from app.modules.dashboard.schemas import DashboardSummaryOut
from app.modules.dashboard.service import DashboardService

router = APIRouter(tags=["dashboard"])


@router.get(
    "/businesses/{business_id}/dashboard/summary",
    response_model=DashboardSummaryOut,
)
def get_dashboard_summary(
    business_id: uuid.UUID,
    db: Session = Depends(get_db),
) -> DashboardSummaryOut:
    return DashboardService(db).get_summary(business_id)
