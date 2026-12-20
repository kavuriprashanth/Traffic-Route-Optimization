"""Unit & integration tests for TomTom live traffic, incidents, routing, and optimizer."""

from __future__ import annotations

from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app
from app.services.tomtom.flow import estimate_vc_from_speeds


def _settings(tmp_path: Path, **overrides) -> Settings:
    defaults = {
        "app_version": "0.4.0-test",
        "allowed_origins": ["http://localhost:5173"],
        "tomtom_api_key": "tomtom-secret-test-key-xyz",
        "tomtom_base_url": "https://tomtom.example.test",
        "traffic_refresh_seconds": 60,
        "valhalla_url": "",
        "stadia_api_key": "",
        "osrm_url": "https://osrm.example.test",
        "nominatim_url": "https://nominatim.example.test",
        "nominatim_user_agent": "MeridianTest/0.4",
        "db_path": tmp_path / "tomtom_test.db",
    }
    defaults.update(overrides)
    return Settings(**defaults)


def test_estimate_vc_inverts_bpr_honestly() -> None:
    # Free-flow speed >= current speed -> 0.0 when equal
    assert estimate_vc_from_speeds(40.0, 40.0) == 0.0
    assert estimate_vc_from_speeds(45.0, 40.0) == 0.0
    # When t/t0 = 1.15 -> delay_ratio = 0.15 = b * (V/C)^4 -> V/C = 1.0
    assert estimate_vc_from_speeds(40.0 / 1.15, 40.0) == pytest.approx(1.0, abs=0.01)
    assert estimate_vc_from_speeds(0.0, 40.0) is None


def test_tomtom_flow_incidents_caching_observations_and_key_redaction(tmp_path: Path) -> None:
    counts = {"flow": 0, "incidents": 0}
    secret = "tomtom-secret-test-key-xyz"

    def handler(request: httpx.Request) -> httpx.Response:
        path = request.url.path
        if "flowSegmentData" in path:
            counts["flow"] += 1
            return httpx.Response(
                200,
                json={
                    "flowSegmentData": {
                        "frc": "FRC3",
                        "currentSpeed": 24,
                        "freeFlowSpeed": 48,
                        "currentTravelTime": 120,
                        "freeFlowTravelTime": 60,
                        "confidence": 0.92,
                        "roadClosure": False,
                        "coordinates": {
                            "coordinate": [
                                {"latitude": 17.4401, "longitude": 78.3489},
                                {"latitude": 17.4450, "longitude": 78.3590},
                            ]
                        },
                    }
                },
            )
        if "incidentDetails" in path:
            counts["incidents"] += 1
            return httpx.Response(
                200,
                json={
                    "incidents": [
                        {
                            "type": "Feature",
                            "geometry": {
                                "type": "LineString",
                                "coordinates": [[78.3500, 17.4410], [78.3550, 17.4440]],
                            },
                            "properties": {
                                "id": "TTI-1",
                                "iconCategory": 6,
                                "magnitudeOfDelay": 3,
                                "from": "Gachibowli",
                                "to": "HITEC City",
                                "length": 600.0,
                                "delay": 240,
                                "roadNumbers": ["ORR"],
                                "events": [{"code": 101, "description": "Stationary traffic"}],
                            },
                        }
                    ]
                },
            )
        return httpx.Response(404)

    app = create_app(
        _settings(tmp_path, tomtom_api_key=secret),
        tomtom_transport=httpx.MockTransport(handler),
    )
    client = TestClient(app)

    # Health reports boolean only, never leaks API key
    health = client.get("/api/v1/health")
    assert health.status_code == 200
    assert secret not in health.text
    assert health.json()["providers_configured"]["tomtom_live"] is True
    assert health.json()["traffic_mode"] == "live_tomtom"

    # First live call hits provider and logs SQLite trend observation
    r1 = client.get("/api/v1/live/traffic")
    assert r1.status_code == 200
    assert secret not in r1.text
    d1 = r1.json()
    assert d1["connection_state"] == "live"
    assert d1["cached"] is False
    assert d1["kpis"]["avg_observed_speed_kmh"] == 24.0
    assert d1["kpis"]["congestion_index"] == 50.0
    assert d1["kpis"]["live_incident_count"] == 1
    assert d1["kpis"]["traffic_volume"] is None
    assert d1["sources"]["avg_observed_speed_kmh"] == "LIVE"
    assert d1["sources"]["congestion_index"] == "ESTIMATED"
    assert d1["sources"]["mean_estimated_vc"] == "ESTIMATED"
    assert d1["sources"]["traffic_volume"] == "UNAVAILABLE"
    assert len(d1["trend_history"]) == 1

    flow_calls_after_first = counts["flow"]
    inc_calls_after_first = counts["incidents"]

    # Second call hits TTL cache with zero extra TomTom HTTP requests
    r2 = client.get("/api/v1/live/traffic")
    assert r2.status_code == 200
    assert r2.json()["cached"] is True
    assert counts["flow"] == flow_calls_after_first
    assert counts["incidents"] == inc_calls_after_first


def test_tomtom_routing_vehicle_profiles_priority_and_auth_fallback(tmp_path: Path) -> None:
    seen_params: list[dict[str, str]] = []
    secret = "tomtom-secret-test-key-xyz"

    def route_handler(request: httpx.Request) -> httpx.Response:
        if "incidentDetails" in request.url.path:
            return httpx.Response(200, json={"incidents": []})
        if "calculateRoute" in request.url.path:
            seen_params.append(dict(request.url.params))
            is_truck = request.url.params.get("travelMode") == "truck"
            return httpx.Response(
                200,
                json={
                    "routes": [
                        {
                            "summary": {
                                "lengthInMeters": 28800 if is_truck else 22100,
                                "travelTimeInSeconds": 4000 if is_truck else 2400,
                                "noTrafficTravelTimeInSeconds": 3600 if is_truck else 2200,
                                "trafficDelayInSeconds": 0,
                            },
                            "legs": [
                                {
                                    "points": [
                                        {"latitude": 17.4401, "longitude": 78.3489},
                                        {"latitude": 17.4450, "longitude": 78.4200},
                                        {"latitude": 17.4399, "longitude": 78.4983},
                                    ]
                                }
                            ],
                            "sections": [
                                {
                                    "startPointIndex": 0,
                                    "endPointIndex": 1,
                                    "sectionType": "TRAFFIC",
                                    "magnitudeOfDelay": 2,
                                }
                            ],
                            "guidance": {
                                "instructions": [
                                    {
                                        "message": "Head east on ISB Road",
                                        "routeOffsetInMeters": 5000,
                                        "travelTimeInSeconds": 600,
                                        "street": "ISB Road",
                                    }
                                ]
                            },
                        },
                        {
                            "summary": {
                                "lengthInMeters": 34500 if is_truck else 19500,
                                "travelTimeInSeconds": 4900 if is_truck else 2800,
                                "noTrafficTravelTimeInSeconds": 4400 if is_truck else 2300,
                                "trafficDelayInSeconds": 300,
                            },
                            "legs": [
                                {
                                    "points": [
                                        {"latitude": 17.4401, "longitude": 78.3489},
                                        {"latitude": 17.4100, "longitude": 78.4300},
                                        {"latitude": 17.4399, "longitude": 78.4983},
                                    ]
                                }
                            ],
                            "sections": [],
                            "guidance": {"instructions": []},
                        },
                    ]
                },
            )
        return httpx.Response(404)

    app = create_app(
        _settings(tmp_path, tomtom_api_key=secret),
        tomtom_transport=httpx.MockTransport(route_handler),
    )
    client = TestClient(app)

    # Fastest favors route 0 (2400s < 2800s); shortest favors route 1 (19.5 km < 22.1 km)
    base_req = {
        "origin": {"lat": 17.4401, "lng": 78.3489},
        "destination": {"lat": 17.4399, "lng": 78.4983},
        "mode": "car",
        "priority": "fastest",
    }
    fast = client.post("/api/v1/alternatives", json=base_req)
    assert fast.status_code == 200
    assert secret not in fast.text
    fd = fast.json()
    assert fd["live_traffic_applied"] is True
    assert fd["traffic_mode"] == "live_tomtom"
    assert fd["primary_provider"] == "tomtom_routing"
    assert fd["routes"][0]["recommended"] is True
    assert fd["routes"][0]["distance_km"] == 22.1
    assert "live TomTom traffic data" in fd["routes"][0]["selection_reason"]

    short = client.post("/api/v1/alternatives", json={**base_req, "priority": "shortest"})
    assert short.status_code == 200
    assert short.json()["routes"][0]["distance_km"] == 19.5

    truck = client.post("/api/v1/alternatives", json={**base_req, "mode": "truck"})
    assert truck.status_code == 200
    assert truck.json()["routes"][0]["distance_km"] == 28.8
    truck_call = [p for p in seen_params if p.get("travelMode") == "truck"][0]
    assert truck_call["vehicleCommercial"] == "true"
    assert truck_call["language"] == "en-US"
    assert truck_call["traffic"] == "true"

    # Invalid API key (401) must fail gracefully to fallback & NEVER claim LIVE
    def auth_fail_handler(request: httpx.Request) -> httpx.Response:
        if "tomtom.example.test" in str(request.url):
            return httpx.Response(401, text=f"bad key {secret}")
        return httpx.Response(503, text="osrm down")

    fail_app = create_app(
        _settings(tmp_path / "fail", tomtom_api_key=secret),
        tomtom_transport=httpx.MockTransport(auth_fail_handler),
        routing_transport=httpx.MockTransport(auth_fail_handler),
    )
    fc = TestClient(fail_app)
    live_fail = fc.get("/api/v1/live/traffic")
    assert live_fail.status_code == 200
    assert secret not in live_fail.text
    assert live_fail.json()["connection_state"] == "auth_error"
    assert live_fail.json()["sources"]["avg_observed_speed_kmh"] == "UNAVAILABLE"

    route_fail = fc.post("/api/v1/route", json=base_req)
    assert route_fail.status_code == 200
    assert secret not in route_fail.text
    rf = route_fail.json()
    assert rf["live_traffic_applied"] is False
    assert rf["traffic_mode"] == "simulated_bpr"
    assert rf["primary_provider"] == "hyderabad_osmnx_graph"
    assert "TomTom routing unavailable" in (rf["provider_status"] or "")


def test_stale_cache_served_on_rate_limit(tmp_path: Path) -> None:
    should_429 = {"flag": False}

    def flaky_handler(request: httpx.Request) -> httpx.Response:
        if should_429["flag"]:
            return httpx.Response(429, text="rate limit")
        if "flowSegmentData" in request.url.path:
            return httpx.Response(
                200,
                json={
                    "flowSegmentData": {
                        "currentSpeed": 30,
                        "freeFlowSpeed": 50,
                        "currentTravelTime": 100,
                        "freeFlowTravelTime": 60,
                        "confidence": 0.9,
                        "coordinates": {"coordinate": [{"latitude": 17.44, "longitude": 78.35}]},
                    }
                },
            )
        return httpx.Response(200, json={"incidents": []})

    app = create_app(
        _settings(tmp_path, traffic_refresh_seconds=15),
        tomtom_transport=httpx.MockTransport(flaky_handler),
    )
    client = TestClient(app)

    ok = client.get("/api/v1/live/traffic")
    assert ok.json()["connection_state"] == "live"
    assert ok.json()["stale"] is False

    # Bypass TTL via manual refresh while TomTom returns 429 -> returns stale cache honestly
    should_429["flag"] = True
    app.state.live_manager._last_manual_refresh = 0.0
    stale = client.post("/api/v1/live/refresh")
    assert stale.status_code == 200
    assert stale.json()["stale"] is True
    assert stale.json()["connection_state"] == "stale"
    assert stale.json()["kpis"]["avg_observed_speed_kmh"] == 30.0
