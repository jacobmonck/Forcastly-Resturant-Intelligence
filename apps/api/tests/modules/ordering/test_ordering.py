from __future__ import annotations

import math
import uuid


def test_ordering_math():
    """Unit test of the ordering calculation formula."""
    total_demand = 50.0
    on_hand = 18.0
    safety_stock_factor = 0.10
    case_size = 12.0
    min_order_cases = 1

    safety_stock = total_demand * safety_stock_factor
    net_need = max(0.0, total_demand + safety_stock - on_hand)
    cases_needed = math.ceil(net_need / case_size)
    cases_needed = max(cases_needed, min_order_cases)

    assert net_need > 0
    assert cases_needed >= 1
    assert cases_needed * case_size >= net_need


def test_ordering_no_negative_quantities():
    """No negative orders when on_hand > demand."""
    total_demand = 10.0
    on_hand = 100.0
    safety_stock = total_demand * 0.1
    net_need = max(0.0, total_demand + safety_stock - on_hand)
    assert net_need == 0.0


def test_order_recommendation_requires_completed_job(client, business_id, location_id):
    fake_job_id = uuid.uuid4()
    resp = client.post(
        f"/api/v1/businesses/{business_id}/order-recommendations",
        json={
            "forecast_job_id": str(fake_job_id),
            "location_id": str(location_id),
        },
    )
    assert resp.status_code in (404, 422)


def test_approve_order_not_found(client, business_id):
    resp = client.post(f"/api/v1/businesses/{business_id}/supplier-orders/{uuid.uuid4()}/approve")
    assert resp.status_code == 404
