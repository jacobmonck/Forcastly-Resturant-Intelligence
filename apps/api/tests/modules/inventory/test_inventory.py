from __future__ import annotations


def test_record_inventory_snapshot(client, business_id, location_id):
    ing_resp = client.post(
        f"/api/v1/businesses/{business_id}/ingredients", json={"name": "Milk", "unit": "L"}
    )
    ing_id = ing_resp.json()["id"]

    resp = client.post(
        f"/api/v1/businesses/{business_id}/inventory-snapshots",
        json={
            "location_id": str(location_id),
            "ingredient_id": ing_id,
            "snapshot_date": "2026-06-01",
            "quantity_on_hand": 50.0,
            "unit": "L",
        },
    )
    assert resp.status_code == 201
    assert resp.json()["quantity_on_hand"] == 50.0


def test_list_inventory(client, business_id, location_id):
    ing_resp = client.post(
        f"/api/v1/businesses/{business_id}/ingredients", json={"name": "Eggs", "unit": "dozen"}
    )
    ing_id = ing_resp.json()["id"]
    client.post(
        f"/api/v1/businesses/{business_id}/inventory-snapshots",
        json={
            "location_id": str(location_id),
            "ingredient_id": ing_id,
            "snapshot_date": "2026-06-01",
            "quantity_on_hand": 10.0,
            "unit": "dozen",
        },
    )
    resp = client.get(f"/api/v1/businesses/{business_id}/inventory")
    assert resp.status_code == 200
    assert resp.json()["total"] >= 1
