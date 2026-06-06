from __future__ import annotations

import logging
import uuid

logger = logging.getLogger(__name__)


def run_pos_sync(connection_id: str, sync_type: str = "orders") -> None:
    from app.database import get_session_factory
    from app.modules.pos_integrations.service import POSSyncService

    factory = get_session_factory()
    with factory() as db:
        svc = POSSyncService(db)
        try:
            svc.run_sync(uuid.UUID(connection_id), sync_type=sync_type)
            db.commit()
            logger.info("POS sync completed for connection %s", connection_id)
        except Exception as e:
            logger.error("POS sync failed for connection %s: %s", connection_id, e)
