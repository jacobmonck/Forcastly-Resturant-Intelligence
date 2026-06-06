from __future__ import annotations

import uuid


def test_create_location(client, business_id):
    resp = client.post(
        f"/api/v1/businesses/{business_id}/locations",
        json={
            "name": "Downtown",
            "city": "Chicago",
            "country": "US",
            "timezone": "America/Chicago",
            "latitude": 41.8781,
            "longitude": -87.6298,
        },
    )
    assert resp.status_code == 201
    data = resp.json()
    assert data["name"] == "Downtown"
    assert str(data["business_id"]) == str(business_id)


def test_list_locations(client, business_id):
    client.post(f"/api/v1/businesses/{business_id}/locations", json={"name": "Loc A"})
    client.post(f"/api/v1/businesses/{business_id}/locations", json={"name": "Loc B"})
    resp = client.get(f"/api/v1/businesses/{business_id}/locations")
    assert resp.status_code == 200
    data = resp.json()
    assert data["total"] >= 2


def test_location_tenant_isolation(client, business_id):
    other_biz_resp = client.post(
        "/api/v1/businesses", json={"name": "Other Biz", "slug": "other-biz-loc"}
    )
    other_biz_id = other_biz_resp.json()["id"]

    client.post(f"/api/v1/businesses/{business_id}/locations", json={"name": "My Location"})
    resp = client.get(f"/api/v1/businesses/{other_biz_id}/locations")
    assert resp.status_code == 200
    for loc in resp.json()["items"]:
        assert str(loc["business_id"]) == str(other_biz_id)


def test_get_location_not_found(client, business_id):
    resp = client.get(f"/api/v1/businesses/{business_id}/locations/{uuid.uuid4()}")
    assert resp.status_code == 404


def test_update_location(client, business_id):
    create_resp = client.post(
        f"/api/v1/businesses/{business_id}/locations",
        json={"name": "Update Test"},
    )
    lid = create_resp.json()["id"]
    patch_resp = client.patch(
        f"/api/v1/businesses/{business_id}/locations/{lid}",
        json={"name": "Updated"},
    )
    assert patch_resp.status_code == 200
    assert patch_resp.json()["name"] == "Updated"
