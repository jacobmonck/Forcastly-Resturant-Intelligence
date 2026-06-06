from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.modules.items.schemas import ItemCreate, ItemOut, ItemUpdate
from app.modules.items.service import ItemService
from app.shared.pagination import PaginatedResponse, PaginationParams

router = APIRouter(prefix="/businesses/{business_id}/items", tags=["items"])


@router.post("", response_model=ItemOut, status_code=201)
def create_item(
    business_id: uuid.UUID,
    payload: ItemCreate,
    db: Session = Depends(get_db),
) -> ItemOut:
    svc = ItemService(db)
    item = svc.create(business_id, payload)
    db.commit()
    return ItemOut.model_validate(item)


@router.get("", response_model=PaginatedResponse[ItemOut])
def list_items(
    business_id: uuid.UUID,
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=500),
    db: Session = Depends(get_db),
) -> PaginatedResponse[ItemOut]:
    svc = ItemService(db)
    params = PaginationParams(page=page, page_size=page_size)
    items, total = svc.list_by_business(business_id, offset=params.offset, limit=params.limit)
    return PaginatedResponse[ItemOut].create(
        items=[ItemOut.model_validate(i) for i in items],
        total=total,
        params=params,
    )


@router.get("/{item_id}", response_model=ItemOut)
def get_item(
    business_id: uuid.UUID,
    item_id: uuid.UUID,
    db: Session = Depends(get_db),
) -> ItemOut:
    svc = ItemService(db)
    return ItemOut.model_validate(svc.get(item_id, business_id))


@router.patch("/{item_id}", response_model=ItemOut)
def update_item(
    business_id: uuid.UUID,
    item_id: uuid.UUID,
    payload: ItemUpdate,
    db: Session = Depends(get_db),
) -> ItemOut:
    svc = ItemService(db)
    item = svc.update(item_id, business_id, payload)
    db.commit()
    return ItemOut.model_validate(item)
