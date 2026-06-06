from __future__ import annotations

import uuid
from datetime import date, datetime

from sqlalchemy import Boolean, Date, DateTime, Float, ForeignKey, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base
from app.shared.db_types import FlexibleUUID
from app.shared.timestamps import utcnow


class CovariateObservation(Base):
    """Stores all external covariates used for forecasting: weather, calendar, promotions."""

    __tablename__ = "covariate_observations"
    __table_args__ = (
        UniqueConstraint("business_id", "location_id", "date", "kind", name="uq_covariate_obs"),
    )

    id: Mapped[uuid.UUID] = mapped_column(FlexibleUUID(), primary_key=True, default=uuid.uuid4)
    business_id: Mapped[uuid.UUID] = mapped_column(
        FlexibleUUID(), ForeignKey("businesses.id", ondelete="CASCADE"), nullable=False, index=True
    )
    location_id: Mapped[uuid.UUID] = mapped_column(
        FlexibleUUID(), ForeignKey("locations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    kind: Mapped[str] = mapped_column(String(50), nullable=False)
    float_value: Mapped[float | None] = mapped_column(Float, nullable=True)
    int_value: Mapped[int | None] = mapped_column(Integer, nullable=True)
    bool_value: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    source: Mapped[str | None] = mapped_column(String(50), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )
