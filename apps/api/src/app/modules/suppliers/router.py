from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.modules.suppliers.schemas import (
    SupplierCreate,
    SupplierItemCreate,
    SupplierItemOut,
    SupplierItemUpdate,
    SupplierOut,
    SupplierUpdate,
)
from app.modules.suppliers.service import SupplierService
from app.shared.pagination import PaginatedResponse, PaginationParams

router = APIRouter(tags=["suppliers"])


@router.post("/businesses/{business_id}/suppliers", response_model=SupplierOut, status_code=201)
def create_supplier(
    business_id: uuid.UUID,
    payload: SupplierCreate,
    db: Session = Depends(get_db),
) -> SupplierOut:
    svc = SupplierService(db)
    s = svc.create(business_id, payload)
    db.commit()
    return SupplierOut.model_validate(s)


@router.get("/businesses/{business_id}/suppliers", response_model=PaginatedResponse[SupplierOut])
def list_suppliers(
    business_id: uuid.UUID,
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=500),
    db: Session = Depends(get_db),
) -> PaginatedResponse[SupplierOut]:
    svc = SupplierService(db)
    params = PaginationParams(page=page, page_size=page_size)
    items, total = svc.list_by_business(business_id, offset=params.offset, limit=params.limit)
    return PaginatedResponse[SupplierOut].create(
        items=[SupplierOut.model_validate(s) for s in items],
        total=total,
        params=params,
    )


@router.get(
    "/businesses/{business_id}/suppliers/{supplier_id}",
    response_model=SupplierOut,
)
def get_supplier(
    business_id: uuid.UUID,
    supplier_id: uuid.UUID,
    db: Session = Depends(get_db),
) -> SupplierOut:
    svc = SupplierService(db)
    return SupplierOut.model_validate(svc.get(supplier_id, business_id))


@router.patch(
    "/businesses/{business_id}/suppliers/{supplier_id}",
    response_model=SupplierOut,
)
def update_supplier(
    business_id: uuid.UUID,
    supplier_id: uuid.UUID,
    payload: SupplierUpdate,
    db: Session = Depends(get_db),
) -> SupplierOut:
    svc = SupplierService(db)
    supplier = svc.update(business_id, supplier_id, payload)
    db.commit()
    return SupplierOut.model_validate(supplier)


@router.post(
    "/businesses/{business_id}/suppliers/{supplier_id}/items",
    response_model=SupplierItemOut,
    status_code=201,
)
def add_supplier_item(
    business_id: uuid.UUID,
    supplier_id: uuid.UUID,
    payload: SupplierItemCreate,
    db: Session = Depends(get_db),
) -> SupplierItemOut:
    svc = SupplierService(db)
    si = svc.add_item(business_id, supplier_id, payload)
    db.commit()
    return SupplierItemOut.model_validate(si)


@router.get(
    "/businesses/{business_id}/suppliers/{supplier_id}/items",
    response_model=PaginatedResponse[SupplierItemOut],
)
def list_supplier_items(
    business_id: uuid.UUID,
    supplier_id: uuid.UUID,
    page: int = Query(1, ge=1),
    page_size: int = Query(100, ge=1, le=500),
    db: Session = Depends(get_db),
) -> PaginatedResponse[SupplierItemOut]:
    svc = SupplierService(db)
    params = PaginationParams(page=page, page_size=page_size)
    items, total = svc.list_items(
        supplier_id, business_id, offset=params.offset, limit=params.limit
    )
    return PaginatedResponse[SupplierItemOut].create(
        items=[SupplierItemOut.model_validate(i) for i in items],
        total=total,
        params=params,
    )


@router.patch(
    "/businesses/{business_id}/supplier-items/{supplier_item_id}",
    response_model=SupplierItemOut,
)
def update_supplier_item(
    business_id: uuid.UUID,
    supplier_item_id: uuid.UUID,
    payload: SupplierItemUpdate,
    db: Session = Depends(get_db),
) -> SupplierItemOut:
    svc = SupplierService(db)
    si = svc.update_item(business_id, supplier_item_id, payload)
    db.commit()
    return SupplierItemOut.model_validate(si)
