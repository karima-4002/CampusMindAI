"""Smoke tests for the monitoring endpoint and the health route."""

from fastapi.testclient import TestClient

from backend.main import app


def test_metrics_endpoint_exposed():
    with TestClient(app) as client:
        response = client.get("/metrics")
    assert response.status_code == 200
    assert "http_requests_total" in response.text or "http_request" in response.text


def test_root():
    with TestClient(app) as client:
        response = client.get("/")
    assert response.status_code == 200
    assert response.json()["health_url"] == "/api/health"
