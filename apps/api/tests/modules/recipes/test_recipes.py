from __future__ import annotations


def test_create_ingredient(client, business_id):
    resp = client.post(
        f"/api/v1/businesses/{business_id}/ingredients",
        json={
            "name": "Beef Patty",
            "unit": "kg",
        },
    )
    assert resp.status_code == 201
    assert resp.json()["name"] == "Beef Patty"


def test_create_recipe(client, business_id, item_id):
    ing_resp = client.post(
        f"/api/v1/businesses/{business_id}/ingredients",
        json={
            "name": "Bun",
            "unit": "each",
        },
    )
    ing_id = ing_resp.json()["id"]

    resp = client.post(
        f"/api/v1/businesses/{business_id}/recipes",
        json={
            "item_id": str(item_id),
            "name": "Classic Burger",
            "yield_units": 1.0,
            "components": [{"ingredient_id": ing_id, "quantity": 1.0, "unit": "each"}],
        },
    )
    assert resp.status_code == 201
    data = resp.json()
    assert data["name"] == "Classic Burger"
    assert len(data["components"]) == 1


def test_get_item_recipe(client, business_id, item_id):
    ing_resp = client.post(
        f"/api/v1/businesses/{business_id}/ingredients", json={"name": "Patty", "unit": "kg"}
    )
    ing_id = ing_resp.json()["id"]
    client.post(
        f"/api/v1/businesses/{business_id}/recipes",
        json={
            "item_id": str(item_id),
            "name": "My Burger",
            "yield_units": 1.0,
            "components": [{"ingredient_id": ing_id, "quantity": 0.2, "unit": "kg"}],
        },
    )
    resp = client.get(f"/api/v1/businesses/{business_id}/items/{item_id}/recipe")
    assert resp.status_code == 200
    assert resp.json()["item_id"] == str(item_id)


def test_duplicate_recipe_fails(client, business_id, item_id):
    ing_resp = client.post(
        f"/api/v1/businesses/{business_id}/ingredients", json={"name": "Dup Ing", "unit": "g"}
    )
    ing_id = ing_resp.json()["id"]
    payload = {
        "item_id": str(item_id),
        "name": "Dup Recipe",
        "yield_units": 1.0,
        "components": [{"ingredient_id": ing_id, "quantity": 1.0, "unit": "g"}],
    }
    client.post(f"/api/v1/businesses/{business_id}/recipes", json=payload)
    resp = client.post(f"/api/v1/businesses/{business_id}/recipes", json=payload)
    assert resp.status_code == 409
