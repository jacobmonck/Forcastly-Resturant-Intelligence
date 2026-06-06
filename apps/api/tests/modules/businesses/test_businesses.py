from __future__ import annotations

import uuid


def test_create_business(client):
    resp = client.post(
        "/api/v1/businesses",
        json={
            "name": "Acme Burgers",
            "slug": "acme-burgers",
            "timezone": "America/Chicago",
        },
    )
    assert resp.status_code == 201
    data = resp.json()
    assert data["name"] == "Acme Burgers"
    assert data["slug"] == "acme-burgers"
    assert "id" in data


def test_create_business_duplicate_slug(client):
    payload = {"name": "Dupe Bistro", "slug": "dupe-bistro"}
    client.post("/api/v1/businesses", json=payload)
    resp = client.post("/api/v1/businesses", json=payload)
    assert resp.status_code == 409


def test_get_business(client):
    resp = client.post("/api/v1/businesses", json={"name": "Get Test", "slug": "get-test"})
    created = resp.json()
    resp2 = client.get(f"/api/v1/businesses/{created['id']}")
    assert resp2.status_code == 200
    assert resp2.json()["id"] == created["id"]


def test_get_business_not_found(client):
    resp = client.get(f"/api/v1/businesses/{uuid.uuid4()}")
    assert resp.status_code == 404
    assert "error" in resp.json()


def test_list_businesses(client):
    client.post("/api/v1/businesses", json={"name": "List B1", "slug": "list-b1"})
    client.post("/api/v1/businesses", json={"name": "List B2", "slug": "list-b2"})
    resp = client.get("/api/v1/businesses")
    assert resp.status_code == 200
    data = resp.json()
    assert "items" in data
    assert "total" in data
    assert data["total"] >= 2


def test_tenant_isolation(client):
    r1 = client.post("/api/v1/businesses", json={"name": "Biz A", "slug": "biz-a-iso"})
    r2 = client.post("/api/v1/businesses", json={"name": "Biz B", "slug": "biz-b-iso"})
    id1 = r1.json()["id"]
    id2 = r2.json()["id"]
    assert id1 != id2

    resp = client.get(f"/api/v1/businesses/{id1}")
    assert resp.json()["slug"] == "biz-a-iso"
