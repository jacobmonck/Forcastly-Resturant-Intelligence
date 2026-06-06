from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.modules.inventory.schemas import InventorySnapshotCreate, InventorySnapshotOut
from app.modules.inventory.service import InventoryService
from app.shared.pagination import PaginatedResponse, PaginationParams

router = APIRouter(tags=["inventory"])


@router.post(
    "/businesses/{business_id}/inventory-snapshots",
    response_model=InventorySnapshotOut,
    status_code=201,
)
def create_inventory_snapshot(
    business_id: uuid.UUID,
    payload: InventorySnapshotCreate,
    db: Session = Depends(get_db),
) -> InventorySnapshotOut:
    svc = InventoryService(db)
    snap = svc.record_snapshot(business_id, payload)
    db.commit()
    return InventorySnapshotOut.model_validate(snap)


@router.get(
    "/businesses/{business_id}/inventory",
    response_model=PaginatedResponse[InventorySnapshotOut],
)
def list_inventory(
    business_id: uuid.UUID,
    location_id: uuid.UUID | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(100, ge=1, le=500),
    db: Session = Depends(get_db),
) -> PaginatedResponse[InventorySnapshotOut]:
    svc = InventoryService(db)
    params = PaginationParams(page=page, page_size=page_size)
    items, total = svc.list_by_business(
        business_id,
        location_id=location_id,
        offset=params.offset,
        limit=params.limit,
    )
    return PaginatedResponse[InventorySnapshotOut].create(
        items=[InventorySnapshotOut.model_validate(s) for s in items],
        total=total,
        params=params,
    )
