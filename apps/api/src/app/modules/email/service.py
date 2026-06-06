from __future__ import annotations

import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.config import get_settings
from app.exceptions import NotFoundError, ValidationError
from app.modules.email.models import EmailMessage
from app.modules.email.providers.base import EmailProvider
from app.modules.email.renderer import render_supplier_order_email
from app.modules.ordering.models import SupplierOrder
from app.modules.suppliers.models import Supplier
from app.shared.timestamps import utcnow

FROM_ADDRESS = "orders@restaurant-intelligence.com"


def get_email_provider() -> EmailProvider:
    settings = get_settings()
    if settings.email_provider == "resend":
        from app.modules.email.providers.resend_provider import ResendEmailProvider

        return ResendEmailProvider()
    elif settings.email_provider == "postmark":
        raise NotImplementedError(
            "Postmark provider not yet implemented — set EMAIL_PROVIDER=resend."
        )
    else:
        from app.modules.email.providers.fake_provider import FakeEmailProvider

        return FakeEmailProvider()


class EmailService:
    def __init__(self, db: Session) -> None:
        self.db = db

    def send_supplier_order(self, supplier_order_id: uuid.UUID) -> EmailMessage:
        so = self.db.scalar(
            select(SupplierOrder)
            .options(selectinload(SupplierOrder.lines))
            .where(SupplierOrder.id == supplier_order_id)
        )
        if not so:
            raise NotFoundError(f"Supplier order {supplier_order_id} not found.")

        if so.status != "approved":
            raise ValidationError("Only approved supplier orders can be emailed.")

        supplier = self.db.get(Supplier, so.supplier_id)
        if not supplier or not supplier.email:
            raise ValidationError(
                f"Supplier {so.supplier_id} has no email address configured.",
                details={"supplier_id": str(so.supplier_id)},
            )

        html_body, text_body = render_supplier_order_email(so, supplier.name)
        subject = f"Purchase Order #{str(so.id)[:8].upper()} — {supplier.name}"

        msg = EmailMessage(
            business_id=so.business_id,
            supplier_order_id=so.id,
            to_address=supplier.email,
            from_address=FROM_ADDRESS,
            subject=subject,
            body_html=html_body,
            body_text=text_body,
            status="pending",
        )
        self.db.add(msg)
        self.db.flush()

        provider = get_email_provider()
        result = provider.send(
            to=supplier.email,
            from_address=FROM_ADDRESS,
            subject=subject,
            html_body=html_body,
            text_body=text_body,
        )

        if result.success:
            msg.provider = get_settings().email_provider
            msg.provider_message_id = result.provider_message_id
            msg.status = "sent"
            msg.sent_at = utcnow()
            so.status = "sent"
            so.email_sent_at = utcnow()
        else:
            msg.status = "failed"
            msg.error_message = result.error_message
            msg.provider = get_settings().email_provider

        self.db.flush()
        return msg
