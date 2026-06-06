from __future__ import annotations

import uuid
from datetime import datetime

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import get_db
from app.modules.email.models import EmailMessage
from app.shared.pagination import PaginatedResponse, PaginationParams

router = APIRouter(tags=["email"])


class EmailStatusOut(BaseModel):
    provider: str
    is_configured: bool
    from_address: str


class EmailMessageOut(BaseModel):
    model_config = {"from_attributes": True}

    id: uuid.UUID
    business_id: uuid.UUID
    supplier_order_id: uuid.UUID | None
    provider: str
    provider_message_id: str | None
    to_address: str
    from_address: str
    subject: str
    status: str
    error_message: str | None
    sent_at: datetime | None
    created_at: datetime


@router.get("/businesses/{business_id}/email/status", response_model=EmailStatusOut)
def get_email_status(business_id: uuid.UUID) -> EmailStatusOut:
    settings = get_settings()
    provider = settings.email_provider
    if provider == "resend":
        configured = bool(settings.resend_api_key)
    elif provider == "postmark":
        configured = bool(settings.postmark_api_key)
    else:
        configured = True  # fake provider always works
    # FROM_ADDRESS is defined in the email service module; keep it in sync.
    from app.modules.email.service import FROM_ADDRESS

    return EmailStatusOut(
        provider=provider,
        is_configured=configured,
        from_address=FROM_ADDRESS,
    )


@router.get(
    "/businesses/{business_id}/email/messages",
    response_model=PaginatedResponse[EmailMessageOut],
)
def list_email_messages(
    business_id: uuid.UUID,
    status: str | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=200),
    db: Session = Depends(get_db),
) -> PaginatedResponse[EmailMessageOut]:
    params = PaginationParams(page=page, page_size=page_size)
    stmt = select(EmailMessage).where(EmailMessage.business_id == business_id)
    if status is not None:
        stmt = stmt.where(EmailMessage.status == status)
    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    stmt = stmt.order_by(EmailMessage.created_at.desc()).offset(params.offset).limit(params.limit)
    items = list(db.scalars(stmt).all())
    return PaginatedResponse[EmailMessageOut].create(
        items=[EmailMessageOut.model_validate(m) for m in items],
        total=total,
        params=params,
    )
