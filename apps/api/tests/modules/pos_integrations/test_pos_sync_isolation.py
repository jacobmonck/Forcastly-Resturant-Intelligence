"""POS sync must reject connection IDs that don't belong to the calling business.

Regression for the audit finding where ``POSSyncService.run_sync`` looked up
the connection by id alone, so a user with access to business A could pass
business B's connection_id and trigger a sync against B.
"""

from __future__ import annotations

import uuid

import pytest

from app.exceptions import NotFoundError
from app.modules.pos_integrations.service import POSConnectionService, POSSyncService


def test_run_sync_rejects_cross_tenant_connection_id(db, business_id):
    other_business_id = uuid.uuid4()
    # Need a real business row for the FK; create the bare minimum.
    from app.modules.businesses.models import Business

    db.add(
        Business(
            id=other_business_id,
            name="Other",
            slug=f"other-{other_business_id.hex[:6]}",
            timezone="UTC",
        )
    )
    db.flush()

    conn_svc = POSConnectionService(db)
    other_conn = conn_svc.connect_square(other_business_id, access_token="tok")
    db.flush()

    sync_svc = POSSyncService(db)
    with pytest.raises(NotFoundError):
        # Caller is operating on `business_id` (from the path), but submits
        # `other_conn.id` (which belongs to a different tenant). Must 404 —
        # leaking "exists but wrong tenant" would be a side-channel.
        sync_svc.run_sync(other_conn.id, business_id, sync_type="orders")


def test_run_sync_accepts_same_tenant_connection_id(db, business_id, monkeypatch):
    conn_svc = POSConnectionService(db)
    conn = conn_svc.connect_square(business_id, access_token="tok")
    db.flush()

    # Avoid hitting the real Square API — stub the provider's sync methods.
    from app.modules.pos_integrations.providers import square_provider

    def _no_locations(self):  # noqa: ANN001
        return []

    monkeypatch.setattr(
        square_provider.SquarePOSProvider, "sync_locations", _no_locations
    )

    sync_svc = POSSyncService(db)
    run = sync_svc.run_sync(conn.id, business_id, sync_type="orders")
    assert run.business_id == business_id
    assert run.connection_id == conn.id
