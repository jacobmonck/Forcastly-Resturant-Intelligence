from __future__ import annotations

import uuid
from datetime import date, datetime

from sqlalchemy import Date, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base
from app.shared.db_types import FlexibleUUID
from app.shared.timestamps import utcnow


class OrderRecommendation(Base):
    __tablename__ = "order_recommendations"

    id: Mapped[uuid.UUID] = mapped_column(FlexibleUUID(), primary_key=True, default=uuid.uuid4)
    business_id: Mapped[uuid.UUID] = mapped_column(
        FlexibleUUID(), ForeignKey("businesses.id", ondelete="CASCADE"), nullable=False, index=True
    )
    forecast_job_id: Mapped[uuid.UUID] = mapped_column(
        FlexibleUUID(), ForeignKey("forecast_jobs.id", ondelete="CASCADE"), nullable=False
    )
    location_id: Mapped[uuid.UUID] = mapped_column(
        FlexibleUUID(), ForeignKey("locations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    status: Mapped[str] = mapped_column(String(20), default="draft", nullable=False)
    recommendation_date: Mapped[date] = mapped_column(Date, nullable=False)
    delivery_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )

    supplier_orders: Mapped[list["SupplierOrder"]] = relationship(
        "SupplierOrder", back_populates="recommendation"
    )


class SupplierOrder(Base):
    __tablename__ = "supplier_orders"

    id: Mapped[uuid.UUID] = mapped_column(FlexibleUUID(), primary_key=True, default=uuid.uuid4)
    business_id: Mapped[uuid.UUID] = mapped_column(
        FlexibleUUID(), ForeignKey("businesses.id", ondelete="CASCADE"), nullable=False, index=True
    )
    recommendation_id: Mapped[uuid.UUID] = mapped_column(
        FlexibleUUID(),
        ForeignKey("order_recommendations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    supplier_id: Mapped[uuid.UUID] = mapped_column(
        FlexibleUUID(), ForeignKey("suppliers.id", ondelete="CASCADE"), nullable=False, index=True
    )
    location_id: Mapped[uuid.UUID] = mapped_column(
        FlexibleUUID(), ForeignKey("locations.id", ondelete="CASCADE"), nullable=False
    )
    status: Mapped[str] = mapped_column(String(20), default="draft", nullable=False)
    total_amount: Mapped[float | None] = mapped_column(Float, nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    email_sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )

    recommendation: Mapped[OrderRecommendation] = relationship(
        "OrderRecommendation", back_populates="supplier_orders"
    )
    lines: Mapped[list["SupplierOrderLine"]] = relationship(
        "SupplierOrderLine", back_populates="order"
    )


class SupplierOrderLine(Base):
    __tablename__ = "supplier_order_lines"

    id: Mapped[uuid.UUID] = mapped_column(FlexibleUUID(), primary_key=True, default=uuid.uuid4)
    supplier_order_id: Mapped[uuid.UUID] = mapped_column(
        FlexibleUUID(),
        ForeignKey("supplier_orders.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    business_id: Mapped[uuid.UUID] = mapped_column(
        FlexibleUUID(), ForeignKey("businesses.id", ondelete="CASCADE"), nullable=False
    )
    ingredient_id: Mapped[uuid.UUID] = mapped_column(
        FlexibleUUID(), ForeignKey("ingredients.id", ondelete="CASCADE"), nullable=False
    )
    supplier_item_id: Mapped[uuid.UUID] = mapped_column(
        FlexibleUUID(), ForeignKey("supplier_items.id", ondelete="CASCADE"), nullable=False
    )
    cases_to_order: Mapped[int] = mapped_column(Integer, nullable=False)
    case_size: Mapped[float] = mapped_column(Float, nullable=False)
    case_unit: Mapped[str] = mapped_column(String(50), nullable=False)
    total_units: Mapped[float] = mapped_column(Float, nullable=False)
    price_per_case: Mapped[float | None] = mapped_column(Float, nullable=True)
    line_total: Mapped[float | None] = mapped_column(Float, nullable=True)
    reason: Mapped[str | None] = mapped_column(Text, nullable=True)

    order: Mapped[SupplierOrder] = relationship("SupplierOrder", back_populates="lines")
