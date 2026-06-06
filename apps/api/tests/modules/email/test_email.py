from __future__ import annotations

import uuid

from app.modules.email.providers.fake_provider import FakeEmailProvider


def test_fake_provider_returns_success():
    provider = FakeEmailProvider()
    result = provider.send(
        to="supplier@example.com",
        from_address="orders@example.com",
        subject="Test Order",
        html_body="<p>Test</p>",
    )
    assert result.success is True
    assert result.provider_message_id is not None


def test_email_send_unapproved_order(client, business_id):
    resp = client.post(
        f"/api/v1/businesses/{business_id}/supplier-orders/{uuid.uuid4()}/send-email"
    )
    assert resp.status_code == 404
