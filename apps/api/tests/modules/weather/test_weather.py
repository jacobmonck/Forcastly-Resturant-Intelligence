from __future__ import annotations

import httpx
import respx


def test_calendar_generate(client, business_id, location_id):
    resp = client.post(
        f"/api/v1/businesses/{business_id}/calendar/generate",
        json={
            "location_id": str(location_id),
            "start_date": "2026-01-01",
            "end_date": "2026-01-07",
            "country_code": "US",
        },
    )
    assert resp.status_code == 200
    assert resp.json()["upserted"] > 0


@respx.mock
def test_weather_sync_history(client, business_id, location_id):
    mock_response = {
        "daily": {
            "time": ["2026-01-01", "2026-01-02"],
            "temperature_2m_max": [5.0, 6.0],
            "temperature_2m_min": [0.0, 1.0],
            "precipitation_sum": [0.1, 0.0],
            "snowfall_sum": [0.0, 0.0],
            "windspeed_10m_max": [10.0, 12.0],
            "relativehumidity_2m_max": [80.0, 75.0],
            "weathercode": [2, 0],
        }
    }
    respx.get("https://api.open-meteo.com/v1/archive").mock(
        return_value=httpx.Response(200, json=mock_response)
    )

    resp = client.post(
        f"/api/v1/businesses/{business_id}/weather/sync-history",
        json={
            "location_id": str(location_id),
            "start_date": "2026-01-01",
            "end_date": "2026-01-02",
        },
    )
    assert resp.status_code == 200
    assert resp.json()["upserted"] > 0


def test_covariate_bulk_upsert(client, business_id, location_id):
    resp = client.post(
        f"/api/v1/businesses/{business_id}/covariates:bulk-upsert",
        json={
            "observations": [
                {
                    "location_id": str(location_id),
                    "date": "2026-01-01",
                    "kind": "temp_high_c",
                    "float_value": 20.0,
                },
                {
                    "location_id": str(location_id),
                    "date": "2026-01-01",
                    "kind": "is_weekend",
                    "bool_value": True,
                },
            ]
        },
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["created"] == 2
