from __future__ import annotations

from unittest.mock import patch


def test_health(client):
    resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.json()["status"] == "ok"


def test_ready_degraded_when_db_fails(client):
    with (
        patch("app.main.check_database_connection", return_value=False),
        patch("app.main.check_redis_connection", return_value=False),
    ):
        resp = client.get("/ready")
        assert resp.status_code == 503
        data = resp.json()
        assert data["checks"]["database"] == "error"
        assert data["checks"]["redis"] == "error"
