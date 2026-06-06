from __future__ import annotations

import uuid

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.modules.suppliers.models import Supplier, SupplierItem


class SupplierRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def create(self, supplier: Supplier) -> Supplier:
        self.db.add(supplier)
        self.db.flush()
        self.db.refresh(supplier)
        return supplier

    def save(self, supplier: Supplier) -> Supplier:
        self.db.flush()
        self.db.refresh(supplier)
        return supplier

    def get_by_id(self, supplier_id: uuid.UUID, business_id: uuid.UUID) -> Supplier | None:
        stmt = select(Supplier).where(
            Supplier.id == supplier_id, Supplier.business_id == business_id
        )
        return self.db.scalar(stmt)

    def list_by_business(
        self, business_id: uuid.UUID, offset: int = 0, limit: int = 100
    ) -> tuple[list[Supplier], int]:
        count = (
            self.db.scalar(
                select(func.count())
                .select_from(Supplier)
                .where(Supplier.business_id == business_id)
            )
            or 0
        )
        stmt = (
            select(Supplier)
            .where(Supplier.business_id == business_id)
            .order_by(Supplier.name)
            .offset(offset)
            .limit(limit)
        )
        return list(self.db.scalars(stmt).all()), count


class SupplierItemRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def create(self, si: SupplierItem) -> SupplierItem:
        self.db.add(si)
        self.db.flush()
        self.db.refresh(si)
        return si

    def save(self, si: SupplierItem) -> SupplierItem:
        self.db.flush()
        self.db.refresh(si)
        return si

    def get_by_id(self, item_id: uuid.UUID, business_id: uuid.UUID) -> SupplierItem | None:
        stmt = select(SupplierItem).where(
            SupplierItem.id == item_id, SupplierItem.business_id == business_id
        )
        return self.db.scalar(stmt)

    def list_by_supplier(
        self, supplier_id: uuid.UUID, business_id: uuid.UUID, offset: int = 0, limit: int = 200
    ) -> tuple[list[SupplierItem], int]:
        stmt = select(SupplierItem).where(
            SupplierItem.supplier_id == supplier_id, SupplierItem.business_id == business_id
        )
        count = self.db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
        stmt = stmt.offset(offset).limit(limit)
        return list(self.db.scalars(stmt).all()), count

    def get_preferred_for_ingredient(
        self,
        ingredient_id: uuid.UUID,
        business_id: uuid.UUID,
    ) -> SupplierItem | None:
        stmt = (
            select(SupplierItem)
            .where(
                SupplierItem.ingredient_id == ingredient_id,
                SupplierItem.business_id == business_id,
                SupplierItem.is_preferred.is_(True),
                SupplierItem.is_active.is_(True),
            )
            .limit(1)
        )
        return self.db.scalar(stmt)

    def get_all_for_ingredients(
        self,
        ingredient_ids: list[uuid.UUID],
        business_id: uuid.UUID,
    ) -> list[SupplierItem]:
        stmt = select(SupplierItem).where(
            SupplierItem.ingredient_id.in_(ingredient_ids),
            SupplierItem.business_id == business_id,
            SupplierItem.is_active.is_(True),
        )
        return list(self.db.scalars(stmt).all())
