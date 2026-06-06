from __future__ import annotations

import uuid


def test_bulk_upsert_sales_by_id(client, business_id, location_id, item_id):
    resp = client.post(
        f"/api/v1/businesses/{business_id}/sales-observations:bulk-upsert",
        json={
            "observations": [
                {
                    "location_id": str(location_id),
                    "item_id": str(item_id),
                    "date": "2026-01-01",
                    "units_sold": 50.0,
                },
                {
                    "location_id": str(location_id),
                    "item_id": str(item_id),
                    "date": "2026-01-02",
                    "units_sold": 45.0,
                },
            ]
        },
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["created"] == 2
    assert data["errors"] == []


def test_bulk_upsert_sales_by_external_ref(client, business_id, db):
    from app.modules.items.models import Item
    from app.modules.locations.models import Location

    loc = Location(
        business_id=business_id,
        name="ExtRef Loc",
        external_ref="loc-ext-001",
        country="US",
        timezone="UTC",
    )
    item = Item(
        business_id=business_id, name="ExtRef Item", unit="each", external_ref="item-ext-001"
    )
    db.add(loc)
    db.add(item)
    db.flush()

    resp = client.post(
        f"/api/v1/businesses/{business_id}/sales-observations:bulk-upsert",
        json={
            "observations": [
                {
                    "location_external_ref": "loc-ext-001",
                    "item_external_ref": "item-ext-001",
                    "date": "2026-01-05",
                    "units_sold": 30.0,
                }
            ]
        },
    )
    assert resp.status_code == 200
    assert resp.json()["created"] >= 1


def test_bulk_upsert_sales_invalid_location(client, business_id, item_id):
    resp = client.post(
        f"/api/v1/businesses/{business_id}/sales-observations:bulk-upsert",
        json={
            "observations": [
                {
                    "location_id": str(uuid.uuid4()),
                    "item_id": str(item_id),
                    "date": "2026-01-01",
                    "units_sold": 10.0,
                }
            ]
        },
    )
    assert resp.status_code == 200
    data = resp.json()
    assert len(data["errors"]) == 1


def test_list_sales_observations(client, business_id, location_id, item_id):
    client.post(
        f"/api/v1/businesses/{business_id}/sales-observations:bulk-upsert",
        json={
            "observations": [
                {
                    "location_id": str(location_id),
                    "item_id": str(item_id),
                    "date": "2026-02-01",
                    "units_sold": 20.0,
                }
            ]
        },
    )
    resp = client.get(f"/api/v1/businesses/{business_id}/sales-observations")
    assert resp.status_code == 200
    assert resp.json()["total"] >= 1
