"""Phase 0 smoke tests for the Meridian FastAPI health endpoints."""

from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_health_v1_returns_honest_metadata() -> None:
    response = client.get("/api/v1/health")
    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "healthy"
    assert payload["service"] == "meridian-api"
    assert payload["traffic_mode"] == "simulated_bpr"
    assert payload["execution_mode"] == "classical_cpu"


def test_health_root_alias_matches_v1() -> None:
    root_res = client.get("/health")
    v1_res = client.get("/api/v1/health")
    assert root_res.status_code == 200
    assert root_res.json() == v1_res.json()


def test_root_get_and_head_return_200() -> None:
    get_res = client.get("/")
    head_res = client.head("/")
    assert get_res.status_code == 200
    assert get_res.json()["health"] == "/api/v1/health"
    assert head_res.status_code == 200
