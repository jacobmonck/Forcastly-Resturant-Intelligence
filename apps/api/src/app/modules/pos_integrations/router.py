from __future__ import annotations

import uuid
from datetime import datetime

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.database import get_db
from app.modules.pos_integrations.models import POSConnection, POSSyncRun
from app.modules.pos_integrations.service import POSConnectionService, POSSyncService
from app.shared.pagination import PaginatedResponse, PaginationParams

router = APIRouter(tags=["pos"])


class SquareConnectRequest(BaseModel):
    access_token: str


class SquareSyncRequest(BaseModel):
    connection_id: uuid.UUID
    sync_type: str = "orders"


class ConnectionOut(BaseModel):
    model_config = {"from_attributes": True}

    id: uuid.UUID
    business_id: uuid.UUID
    provider: str
    environment: str
    is_active: bool
    last_sync_at: datetime | None = None
    created_at: datetime


class SyncRunOut(BaseModel):
    model_config = {"from_attributes": True}

    id: uuid.UUID
    connection_id: uuid.UUID
    business_id: uuid.UUID
    sync_type: str
    status: str
    records_fetched: int
    records_created: int
    records_updated: int
    error_message: str | None
    started_at: datetime
    completed_at: datetime | None


@router.get(
    "/businesses/{business_id}/pos/connections",
    response_model=PaginatedResponse[ConnectionOut],
)
def list_pos_connections(
    business_id: uuid.UUID,
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=200),
    db: Session = Depends(get_db),
) -> PaginatedResponse[ConnectionOut]:
    params = PaginationParams(page=page, page_size=page_size)
    stmt = select(POSConnection).where(POSConnection.business_id == business_id)
    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    stmt = (
        stmt.order_by(POSConnection.created_at.desc()).offset(params.offset).limit(params.limit)
    )
    items = list(db.scalars(stmt).all())
    return PaginatedResponse[ConnectionOut].create(
        items=[ConnectionOut.model_validate(c) for c in items],
        total=total,
        params=params,
    )


@router.get(
    "/businesses/{business_id}/pos/sync-runs",
    response_model=PaginatedResponse[SyncRunOut],
)
def list_pos_sync_runs(
    business_id: uuid.UUID,
    connection_id: uuid.UUID | None = None,
    status: str | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=200),
    db: Session = Depends(get_db),
) -> PaginatedResponse[SyncRunOut]:
    params = PaginationParams(page=page, page_size=page_size)
    stmt = select(POSSyncRun).where(POSSyncRun.business_id == business_id)
    if connection_id is not None:
        stmt = stmt.where(POSSyncRun.connection_id == connection_id)
    if status is not None:
        stmt = stmt.where(POSSyncRun.status == status)
    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    stmt = stmt.order_by(POSSyncRun.started_at.desc()).offset(params.offset).limit(params.limit)
    items = list(db.scalars(stmt).all())
    return PaginatedResponse[SyncRunOut].create(
        items=[SyncRunOut.model_validate(r) for r in items],
        total=total,
        params=params,
    )


@router.post(
    "/businesses/{business_id}/pos/square/connect", response_model=ConnectionOut, status_code=201
)
def connect_square(
    business_id: uuid.UUID,
    payload: SquareConnectRequest,
    db: Session = Depends(get_db),
) -> ConnectionOut:
    svc = POSConnectionService(db)
    conn = svc.connect_square(business_id, payload.access_token)
    db.commit()
    return ConnectionOut.model_validate(conn)


@router.post("/businesses/{business_id}/pos/square/sync", response_model=dict)
def sync_square(
    business_id: uuid.UUID,
    payload: SquareSyncRequest,
    db: Session = Depends(get_db),
) -> dict:
    svc = POSSyncService(db)
    run = svc.run_sync(payload.connection_id, business_id, sync_type=payload.sync_type)
    db.commit()
    return {
        "sync_run_id": str(run.id),
        "status": run.status,
        "records_fetched": run.records_fetched,
        "error_message": run.error_message,
    }


# A `/webhooks/square` handler used to live here. It was deleted because it
# was mounted under a router that requires authentication (so Square could
# never have reached it), didn't verify the X-Square-Hmacsha256-Signature
# header, and constructed a provider with an empty access token + hardcoded
# sandbox environment. Re-adding it requires:
#   * a dedicated, *unauthenticated* router (webhooks are server-to-server),
#   * `hmac.compare_digest`-based signature verification against a
#     per-connection webhook signing key stored in `pos_connections`,
#   * routing of events to the correct business via the merchant_id in the
#     payload (NOT a path parameter).
# Leaving as a deliberate todo so the misleading scaffolding doesn't suggest
# this surface is finished.
