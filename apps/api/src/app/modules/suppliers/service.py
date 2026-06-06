from __future__ import annotations

import uuid

from sqlalchemy.orm import Session

from app.exceptions import NotFoundError
from app.modules.suppliers.models import Supplier, SupplierItem
from app.modules.suppliers.repository import SupplierItemRepository, SupplierRepository
from app.modules.suppliers.schemas import (
    SupplierCreate,
    SupplierItemCreate,
    SupplierItemUpdate,
    SupplierUpdate,
)
from app.shared.timestamps import utcnow


class SupplierService:
    def __init__(self, db: Session) -> None:
        self.repo = SupplierRepository(db)
        self.item_repo = SupplierItemRepository(db)

    def create(self, business_id: uuid.UUID, payload: SupplierCreate) -> Supplier:
        supplier = Supplier(
            business_id=business_id,
            name=payload.name,
            email=payload.email,
            phone=payload.phone,
            contact_name=payload.contact_name,
            order_lead_days=payload.order_lead_days,
        )
        return self.repo.create(supplier)

    def get(self, supplier_id: uuid.UUID, business_id: uuid.UUID) -> Supplier:
        s = self.repo.get_by_id(supplier_id, business_id)
        if not s:
            raise NotFoundError(f"Supplier {supplier_id} not found.")
        return s

    def list_by_business(
        self, business_id: uuid.UUID, offset: int = 0, limit: int = 100
    ) -> tuple[list[Supplier], int]:
        return self.repo.list_by_business(business_id, offset=offset, limit=limit)

    def add_item(
        self,
        business_id: uuid.UUID,
        supplier_id: uuid.UUID,
        payload: SupplierItemCreate,
    ) -> SupplierItem:
        self.get(supplier_id, business_id)
        si = SupplierItem(
            supplier_id=supplier_id,
            ingredient_id=payload.ingredient_id,
            business_id=business_id,
            supplier_sku=payload.supplier_sku,
            case_size=payload.case_size,
            case_unit=payload.case_unit,
            price_per_case=payload.price_per_case,
            min_order_cases=payload.min_order_cases,
            is_preferred=payload.is_preferred,
        )
        return self.item_repo.create(si)

    def list_items(
        self,
        supplier_id: uuid.UUID,
        business_id: uuid.UUID,
        offset: int = 0,
        limit: int = 200,
    ) -> tuple[list[SupplierItem], int]:
        return self.item_repo.list_by_supplier(supplier_id, business_id, offset=offset, limit=limit)

    def update(
        self,
        business_id: uuid.UUID,
        supplier_id: uuid.UUID,
        payload: SupplierUpdate,
    ) -> Supplier:
        supplier = self.get(supplier_id, business_id)
        data = payload.model_dump(exclude_unset=True)
        for field, value in data.items():
            setattr(supplier, field, value)
        supplier.updated_at = utcnow()
        return self.repo.save(supplier)

    def update_item(
        self,
        business_id: uuid.UUID,
        supplier_item_id: uuid.UUID,
        payload: SupplierItemUpdate,
    ) -> SupplierItem:
        si = self.item_repo.get_by_id(supplier_item_id, business_id)
        if not si:
            raise NotFoundError(f"Supplier item {supplier_item_id} not found.")
        data = payload.model_dump(exclude_unset=True)
        for field, value in data.items():
            setattr(si, field, value)
        si.updated_at = utcnow()
        return self.item_repo.save(si)
