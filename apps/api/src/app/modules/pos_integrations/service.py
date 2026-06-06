from __future__ import annotations

import uuid
from datetime import date, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.exceptions import NotFoundError, ValidationError
from app.modules.pos_integrations.models import POSConnection, POSRawOrder, POSSyncRun
from app.modules.pos_integrations.providers.square_provider import SquarePOSProvider
from app.shared.crypto import decrypt_str, encrypt_str
from app.shared.timestamps import utcnow


class POSConnectionService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.settings = get_settings()

    def connect_square(self, business_id: uuid.UUID, access_token: str) -> POSConnection:
        conn = POSConnection(
            business_id=business_id,
            provider="square",
            # Encrypt at write time — the column was named ``_encrypted``
            # long before this code actually did so. Read paths decrypt via
            # ``decrypt_str`` and tolerate legacy plaintext for the rollout.
            access_token_encrypted=encrypt_str(access_token),
            environment=self.settings.square_environment,
            is_active=True,
        )
        self.db.add(conn)
        self.db.flush()
        return conn

    def get_connection(self, connection_id: uuid.UUID, business_id: uuid.UUID) -> POSConnection:
        stmt = select(POSConnection).where(
            POSConnection.id == connection_id,
            POSConnection.business_id == business_id,
        )
        conn = self.db.scalar(stmt)
        if not conn:
            raise NotFoundError(f"POS connection {connection_id} not found.")
        return conn


class POSSyncService:
    def __init__(self, db: Session) -> None:
        self.db = db

    def run_sync(
        self,
        connection_id: uuid.UUID,
        business_id: uuid.UUID,
        sync_type: str = "orders",
    ) -> POSSyncRun:
        # Enforce that the connection belongs to the business in the path —
        # without this, a user with access to business A could submit B's
        # connection_id and trigger a sync against B's POS. The auth
        # dependency only validates path-business membership, not body-id
        # ownership, so the check has to live here.
        stmt = select(POSConnection).where(
            POSConnection.id == connection_id,
            POSConnection.business_id == business_id,
        )
        conn = self.db.scalar(stmt)
        if not conn:
            raise NotFoundError(f"POS connection {connection_id} not found.")

        run = POSSyncRun(
            connection_id=conn.id,
            business_id=conn.business_id,
            sync_type=sync_type,
            status="running",
        )
        self.db.add(run)
        self.db.flush()

        try:
            if conn.provider == "square":
                provider = SquarePOSProvider(
                    access_token=decrypt_str(conn.access_token_encrypted) or "",
                    environment=conn.environment,
                )
            else:
                raise ValidationError(f"Unknown POS provider: {conn.provider}")

            if sync_type == "locations":
                locations = provider.sync_locations()
                run.records_fetched = len(locations)
            elif sync_type == "items":
                items = provider.sync_items()
                run.records_fetched = len(items)
            elif sync_type == "orders":
                end_date = date.today()
                start_date = end_date - timedelta(days=30)
                locations = provider.sync_locations()
                total = 0
                for loc in locations:
                    orders = provider.sync_orders(loc.external_id, start_date, end_date)
                    total += len(orders)
                    for order in orders:
                        existing = self.db.scalar(
                            select(POSRawOrder).where(
                                POSRawOrder.external_order_id == order.external_id,
                                POSRawOrder.business_id == conn.business_id,
                            )
                        )
                        if not existing:
                            raw = POSRawOrder(
                                business_id=conn.business_id,
                                connection_id=conn.id,
                                provider="square",
                                external_order_id=order.external_id,
                                raw_payload=order.raw_payload,
                                order_date=utcnow().replace(
                                    year=order.order_date.year,
                                    month=order.order_date.month,
                                    day=order.order_date.day,
                                ),
                            )
                            self.db.add(raw)
                run.records_fetched = total
                run.records_created = total

            run.status = "completed"
            run.completed_at = utcnow()
            conn.last_sync_at = utcnow()

        except Exception as e:
            run.status = "failed"
            run.error_message = str(e)[:1000]
            run.completed_at = utcnow()

        self.db.flush()
        return run
