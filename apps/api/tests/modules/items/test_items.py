from __future__ import annotations

import uuid


def test_create_item(client, business_id):
    resp = client.post(
        f"/api/v1/businesses/{business_id}/items",
        json={
            "name": "Burger",
            "unit": "each",
            "is_forecastable": True,
        },
    )
    assert resp.status_code == 201
    data = resp.json()
    assert data["name"] == "Burger"


def test_list_items(client, business_id):
    client.post(f"/api/v1/businesses/{business_id}/items", json={"name": "Fries"})
    client.post(f"/api/v1/businesses/{business_id}/items", json={"name": "Shake"})
    resp = client.get(f"/api/v1/businesses/{business_id}/items")
    assert resp.status_code == 200
    assert resp.json()["total"] >= 2


def test_item_tenant_isolation(client, business_id):
    other_resp = client.post("/api/v1/businesses", json={"name": "Other", "slug": "other-items"})
    other_id = other_resp.json()["id"]
    client.post(f"/api/v1/businesses/{business_id}/items", json={"name": "My Item"})
    resp = client.get(f"/api/v1/businesses/{other_id}/items")
    for item in resp.json()["items"]:
        assert str(item["business_id"]) == str(other_id)


def test_get_item_not_found(client, business_id):
    resp = client.get(f"/api/v1/businesses/{business_id}/items/{uuid.uuid4()}")
    assert resp.status_code == 404


def test_patch_item(client, business_id):
    create_resp = client.post(f"/api/v1/businesses/{business_id}/items", json={"name": "Old Name"})
    item_id = create_resp.json()["id"]
    patch_resp = client.patch(
        f"/api/v1/businesses/{business_id}/items/{item_id}", json={"name": "New Name"}
    )
    assert patch_resp.status_code == 200
    assert patch_resp.json()["name"] == "New Name"
