from __future__ import annotations

import logging
import uuid

logger = logging.getLogger(__name__)


def send_supplier_order_email(supplier_order_id: str) -> None:
    from app.database import get_session_factory
    from app.modules.email.service import EmailService

    factory = get_session_factory()
    with factory() as db:
        svc = EmailService(db)
        try:
            svc.send_supplier_order(uuid.UUID(supplier_order_id))
            db.commit()
            logger.info("Supplier order email sent for order %s", supplier_order_id)
        except Exception as e:
            logger.error("Email send failed for order %s: %s", supplier_order_id, e)
