from __future__ import annotations

import uuid
from datetime import date


def test_dashboard_summary_for_empty_business(client, business_id):
    resp = client.get(f"/api/v1/businesses/{business_id}/dashboard/summary")
    assert resp.status_code == 200
    body = resp.json()
    assert body["business_id"] == str(business_id)
    assert body["latest_forecast"] is None
    assert body["pending_supplier_order_count"] == 0
    assert body["unread_notification_count"] == 0
    integrations = body["integrations"]
    assert integrations["pos_connected"] is False
    assert integrations["weather_provider"] == "open_meteo"
    assert integrations["email_provider"] in {"fake", "resend", "postmark"}


def test_dashboard_summary_includes_pending_orders(client, db, business_id, location_id):
    from app.modules.forecasting.models import ForecastJob
    from app.modules.ordering.models import OrderRecommendation, SupplierOrder
    from app.modules.suppliers.models import Supplier

    supplier = Supplier(
        business_id=business_id,
        name="Acme Produce",
        email="acme@example.com",
    )
    db.add(supplier)
    db.flush()

    job = ForecastJob(
        business_id=business_id,
        status="completed",
        horizon_days=7,
        model_id="test",
    )
    db.add(job)
    db.flush()

    rec = OrderRecommendation(
        business_id=business_id,
        forecast_job_id=job.id,
        location_id=location_id,
        recommendation_date=date(2026, 6, 1),
        status="draft",
    )
    db.add(rec)
    db.flush()

    so = SupplierOrder(
        business_id=business_id,
        recommendation_id=rec.id,
        supplier_id=supplier.id,
        location_id=location_id,
        status="draft",
        total_amount=125.50,
    )
    db.add(so)
    db.commit()

    resp = client.get(f"/api/v1/businesses/{business_id}/dashboard/summary")
    assert resp.status_code == 200
    body = resp.json()
    assert body["pending_supplier_order_count"] == 1
    assert len(body["pending_supplier_orders"]) == 1
    assert body["latest_forecast"]["status"] == "completed"


def test_dashboard_summary_unknown_business(client):
    resp = client.get(f"/api/v1/businesses/{uuid.uuid4()}/dashboard/summary")
    # The endpoint is forgiving for empty businesses — should still 200 with empty data.
    assert resp.status_code == 200
    body = resp.json()
    assert body["pending_supplier_order_count"] == 0
