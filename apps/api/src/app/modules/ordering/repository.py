from __future__ import annotations

import uuid

from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.modules.ordering.models import OrderRecommendation, SupplierOrder


class OrderRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def create_recommendation(self, rec: OrderRecommendation) -> OrderRecommendation:
        self.db.add(rec)
        self.db.flush()
        self.db.refresh(rec)
        return rec

    def get_recommendation(
        self, rec_id: uuid.UUID, business_id: uuid.UUID
    ) -> OrderRecommendation | None:
        stmt = (
            select(OrderRecommendation)
            .options(
                selectinload(OrderRecommendation.supplier_orders).selectinload(SupplierOrder.lines)
            )
            .where(
                OrderRecommendation.id == rec_id,
                OrderRecommendation.business_id == business_id,
            )
        )
        return self.db.scalar(stmt)

    def get_supplier_order(
        self, order_id: uuid.UUID, business_id: uuid.UUID
    ) -> SupplierOrder | None:
        stmt = (
            select(SupplierOrder)
            .options(selectinload(SupplierOrder.lines))
            .where(SupplierOrder.id == order_id, SupplierOrder.business_id == business_id)
        )
        return self.db.scalar(stmt)

    def list_recommendations(
        self,
        business_id: uuid.UUID,
        location_id: uuid.UUID | None = None,
        status: str | None = None,
        offset: int = 0,
        limit: int = 50,
    ) -> tuple[list[OrderRecommendation], int]:
        stmt = select(OrderRecommendation).where(
            OrderRecommendation.business_id == business_id
        )
        if location_id is not None:
            stmt = stmt.where(OrderRecommendation.location_id == location_id)
        if status is not None:
            stmt = stmt.where(OrderRecommendation.status == status)
        total = self.db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
        stmt = (
            stmt.options(
                selectinload(OrderRecommendation.supplier_orders).selectinload(
                    SupplierOrder.lines
                )
            )
            .order_by(OrderRecommendation.created_at.desc())
            .offset(offset)
            .limit(limit)
        )
        return list(self.db.scalars(stmt).all()), total

    def list_supplier_orders(
        self,
        business_id: uuid.UUID,
        status: str | None = None,
        supplier_id: uuid.UUID | None = None,
        location_id: uuid.UUID | None = None,
        offset: int = 0,
        limit: int = 50,
    ) -> tuple[list[SupplierOrder], int]:
        stmt = select(SupplierOrder).where(SupplierOrder.business_id == business_id)
        if status is not None:
            stmt = stmt.where(SupplierOrder.status == status)
        if supplier_id is not None:
            stmt = stmt.where(SupplierOrder.supplier_id == supplier_id)
        if location_id is not None:
            stmt = stmt.where(SupplierOrder.location_id == location_id)
        total = self.db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
        stmt = (
            stmt.options(selectinload(SupplierOrder.lines))
            .order_by(SupplierOrder.created_at.desc())
            .offset(offset)
            .limit(limit)
        )
        return list(self.db.scalars(stmt).all()), total

    def count_pending_supplier_orders(self, business_id: uuid.UUID) -> int:
        stmt = (
            select(func.count())
            .select_from(SupplierOrder)
            .where(
                SupplierOrder.business_id == business_id,
                SupplierOrder.status.in_(["draft", "approved"]),
            )
        )
        return int(self.db.scalar(stmt) or 0)
