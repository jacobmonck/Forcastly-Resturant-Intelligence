from __future__ import annotations


def test_create_supplier(client, business_id):
    resp = client.post(
        f"/api/v1/businesses/{business_id}/suppliers",
        json={
            "name": "Fresh Foods Co",
            "email": "orders@freshfoods.com",
            "order_lead_days": 2,
        },
    )
    assert resp.status_code == 201
    assert resp.json()["name"] == "Fresh Foods Co"


def test_add_supplier_item(client, business_id):
    sup_resp = client.post(
        f"/api/v1/businesses/{business_id}/suppliers",
        json={
            "name": "Meat Supplier",
            "email": "meat@supplier.com",
        },
    )
    sup_id = sup_resp.json()["id"]

    ing_resp = client.post(
        f"/api/v1/businesses/{business_id}/ingredients", json={"name": "Ground Beef", "unit": "kg"}
    )
    ing_id = ing_resp.json()["id"]

    resp = client.post(
        f"/api/v1/businesses/{business_id}/suppliers/{sup_id}/items",
        json={
            "ingredient_id": ing_id,
            "case_size": 10.0,
            "case_unit": "kg",
            "price_per_case": 45.0,
            "min_order_cases": 2,
            "is_preferred": True,
        },
    )
    assert resp.status_code == 201
    data = resp.json()
    assert data["case_size"] == 10.0
    assert data["is_preferred"] is True


def test_list_supplier_items(client, business_id):
    sup_resp = client.post(
        f"/api/v1/businesses/{business_id}/suppliers", json={"name": "Veggie Co"}
    )
    sup_id = sup_resp.json()["id"]
    resp = client.get(f"/api/v1/businesses/{business_id}/suppliers/{sup_id}/items")
    assert resp.status_code == 200
    assert "items" in resp.json()
