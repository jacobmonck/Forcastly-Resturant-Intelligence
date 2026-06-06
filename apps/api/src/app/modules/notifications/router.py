from __future__ import annotations

import uuid
from datetime import datetime

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.database import get_db
from app.modules.notifications.models import Notification
from app.shared.pagination import PaginatedResponse, PaginationParams
from app.shared.timestamps import utcnow

router = APIRouter(tags=["notifications"])


class NotificationOut(BaseModel):
    model_config = {"from_attributes": True}

    id: uuid.UUID
    business_id: uuid.UUID
    kind: str
    title: str
    body: str | None
    reference_type: str | None
    reference_id: str | None
    is_read: bool
    created_at: datetime
    read_at: datetime | None


@router.get(
    "/businesses/{business_id}/notifications", response_model=PaginatedResponse[NotificationOut]
)
def list_notifications(
    business_id: uuid.UUID,
    unread_only: bool = False,
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=200),
    db: Session = Depends(get_db),
) -> PaginatedResponse[NotificationOut]:
    params = PaginationParams(page=page, page_size=page_size)
    stmt = select(Notification).where(Notification.business_id == business_id)
    if unread_only:
        stmt = stmt.where(Notification.is_read.is_(False))
    count = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    stmt = stmt.order_by(Notification.created_at.desc()).offset(params.offset).limit(params.limit)
    items = list(db.scalars(stmt).all())
    return PaginatedResponse[NotificationOut].create(
        items=[NotificationOut.model_validate(n) for n in items],
        total=count,
        params=params,
    )


@router.get("/businesses/{business_id}/notifications/unread-count")
def unread_notification_count(
    business_id: uuid.UUID,
    db: Session = Depends(get_db),
) -> dict[str, int]:
    count = (
        db.scalar(
            select(func.count())
            .select_from(Notification)
            .where(
                Notification.business_id == business_id,
                Notification.is_read.is_(False),
            )
        )
        or 0
    )
    return {"unread": int(count)}


@router.patch(
    "/businesses/{business_id}/notifications/{notification_id}/read",
    response_model=NotificationOut,
)
def mark_notification_read(
    business_id: uuid.UUID,
    notification_id: uuid.UUID,
    db: Session = Depends(get_db),
) -> NotificationOut:
    stmt = select(Notification).where(
        Notification.id == notification_id,
        Notification.business_id == business_id,
    )
    notif = db.scalar(stmt)
    if not notif:
        from app.exceptions import NotFoundError

        raise NotFoundError(f"Notification {notification_id} not found.")
    notif.is_read = True
    notif.read_at = utcnow()
    db.commit()
    return NotificationOut.model_validate(notif)


@router.post("/businesses/{business_id}/notifications/mark-all-read")
def mark_all_notifications_read(
    business_id: uuid.UUID,
    db: Session = Depends(get_db),
) -> dict[str, int]:
    now = utcnow()
    stmt = (
        update(Notification)
        .where(
            Notification.business_id == business_id,
            Notification.is_read.is_(False),
        )
        .values(is_read=True, read_at=now)
    )
    result = db.execute(stmt)
    db.commit()
    return {"updated": int(result.rowcount or 0)}
