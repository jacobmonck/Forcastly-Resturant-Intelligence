from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy.orm import Session

from app.modules.jobs.models import AuditLog
from app.modules.notifications.models import Notification


class AuditLogService:
    def __init__(self, db: Session) -> None:
        self.db = db

    def log(
        self,
        action: str,
        business_id: uuid.UUID | None = None,
        user_id: uuid.UUID | None = None,
        resource_type: str | None = None,
        resource_id: str | None = None,
        details: dict[str, Any] | None = None,
        ip_address: str | None = None,
    ) -> AuditLog:
        entry = AuditLog(
            business_id=business_id,
            user_id=user_id,
            action=action,
            resource_type=resource_type,
            resource_id=resource_id,
            details=details,
            ip_address=ip_address,
        )
        self.db.add(entry)
        return entry


class NotificationService:
    def __init__(self, db: Session) -> None:
        self.db = db

    def create(
        self,
        business_id: uuid.UUID,
        kind: str,
        title: str,
        body: str | None = None,
        reference_type: str | None = None,
        reference_id: str | None = None,
        metadata: dict | None = None,
        user_id: uuid.UUID | None = None,
    ) -> Notification:
        n = Notification(
            business_id=business_id,
            user_id=user_id,
            kind=kind,
            title=title,
            body=body,
            reference_type=reference_type,
            reference_id=reference_id,
            metadata_json=metadata,
        )
        self.db.add(n)
        return n
