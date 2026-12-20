"""Phase 3 FastAPI v1 endpoint tests (offline using mocked HTTP transports)."""

from __future__ import annotations

import json
import time
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app
from app.services.routing_proxy import decode_polyline
from graph.loader import load_network


def _encode_polyline(coords: list[tuple[float, float]], precision: int = 6) -> str:
    factor = 10**precision
    out: list[str] = []
    prev_lat = 0
    prev_lng = 0
    for lat, lng in coords:
        ilat = round(lat * factor)
        ilng = round(lng * factor)
        for delta in (ilat - prev_lat, ilng - prev_lng):
            val = ~(delta << 1) if delta < 0 else (delta << 1)
            while val >= 0x20:
                out.append(chr((0x20 | (val & 0x1F)) + 63))
                val >>= 5
            out.append(chr(val + 63))
        prev_lat, prev_lng = ilat, ilng
    return "".join(out)


def _make_settings(tmp_path: Path, **overrides) -> Settings:
    defaults = {
        "app_version": "0.4.0-test",
        "allowed_origins": ["http://localhost:5173"],
        "tomtom_api_key": "",
        "tomtom_base_url": "https://tomtom.example.test",
        "traffic_refresh_seconds": 60,
        "valhalla_url": "",
        "stadia_api_key": "",
        "osrm_url": "https://osrm.example.test",
        "nominatim_url": "https://nominatim.example.test",
        "nominatim_user_agent": "MeridianTestAgent/0.3",
        "db_path": tmp_path / "test_runs.db",
        "nominatim_min_interval_s": 0.15,
    }
    defaults.update(overrides)
    return Settings(**defaults)


def test_polyline6_roundtrip() -> None:
    pts = [(17.4401, 78.3489), (17.4452, 78.3654), (17.4504, 78.3808)]
    encoded = _encode_polyline(pts, precision=6)
    decoded = decode_polyline(encoded, precision=6)
    assert len(decoded) == len(pts)
    for (elat, elng), (dlat, dlng) in zip(pts, decoded):
        assert dlat == pytest.approx(elat, abs=1e-6)
        assert dlng == pytest.approx(elng, abs=1e-6)


def test_health_never_leaks_api_keys_and_networks_expose_coordinate_system(tmp_path: Path) -> None:
    secret = "super-secret-stadia-token-123"
    app = create_app(_make_settings(tmp_path, stadia_api_key=secret))
    client = TestClient(app)

    res = client.get("/api/v1/health")
    assert res.status_code == 200
    raw = res.text
    assert secret not in raw
    data = res.json()
    assert data["traffic_mode"] == "simulated_bpr"
    assert data["execution_mode"] == "classical_cpu"
    assert data["providers_configured"]["stadia_valhalla"] is True
    assert data["providers_configured"]["valhalla_self_hosted"] is False

    nets = client.get("/api/v1/networks").json()["networks"]
    by_id = {n["id"]: n for n in nets}
    assert by_id["sioux_falls"]["coordinate_system"] == "schematic"
    assert by_id["sioux_falls"]["is_geographic"] is False
    assert by_id["hyderabad"]["coordinate_system"] == "wgs84"
    assert by_id["hyderabad"]["is_geographic"] is True

    sf = client.get("/api/v1/networks/sioux_falls").json()
    assert sf["node_count"] == 24
    assert sf["link_count"] == 76
    assert sf["nodes"][0]["lat"] is None
    assert client.get("/api/v1/networks/unknown").status_code == 404


def test_geocode_local_hub_nominatim_user_agent_cache_and_rate_limit(tmp_path: Path) -> None:
    calls: list[tuple[float, str]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append((time.monotonic(), request.headers.get("User-Agent", "")))
        return httpx.Response(
            200,
            json=[
                {
                    "place_id": 101,
                    "display_name": "Abids, Hyderabad, Telangana, India",
                    "lat": "17.3920",
                    "lon": "78.4730",
                    "type": "suburb",
                }
            ],
        )

    app = create_app(
        _make_settings(tmp_path, nominatim_min_interval_s=0.15),
        geocoding_transport=httpx.MockTransport(handler),
    )
    client = TestClient(app)

    # Local hub hit avoids external call entirely
    hub_res = client.get("/api/v1/geocode", params={"q": "Gachibowli", "limit": 1})
    assert hub_res.status_code == 200
    assert hub_res.json()["results"][0]["source"] == "hyderabad_hubs_local"
    assert len(calls) == 0

    # First external query hits Nominatim with configured User-Agent
    r1 = client.get("/api/v1/geocode", params={"q": "Abids", "limit": 3})
    assert r1.status_code == 200
    assert r1.json()["cached"] is False
    assert r1.json()["results"][0]["source"] == "nominatim"
    assert calls[0][1] == "MeridianTestAgent/0.3"

    # Repeat query hits cache without making a second HTTP call
    r2 = client.get("/api/v1/geocode", params={"q": "  abids  ", "limit": 3})
    assert r2.status_code == 200
    assert r2.json()["cached"] is True
    assert len(calls) == 1

    # Distinct query respects minimum interval rate limit
    r3 = client.get("/api/v1/geocode", params={"q": "Kondapur", "limit": 3})
    assert r3.status_code == 200
    assert len(calls) == 2
    assert calls[1][0] - calls[0][0] >= 0.12

    # Upstream Nominatim failure returns 502 cleanly
    def failing_handler(_: httpx.Request) -> httpx.Response:
        return httpx.Response(503, text="Service unavailable")

    fail_app = create_app(
        _make_settings(tmp_path / "fail"),
        geocoding_transport=httpx.MockTransport(failing_handler),
    )
    fail_client = TestClient(fail_app)
    bad = fail_client.get("/api/v1/geocode", params={"q": "NowherePlace"})
    assert bad.status_code == 502


def test_route_proxy_valhalla_costing_stadia_fallback_and_osrm_fallback(tmp_path: Path) -> None:
    shape = _encode_polyline(
        [(17.4401, 78.3489), (17.4452, 78.3654), (17.4504, 78.3808)], precision=6
    )
    alt_shape = _encode_polyline(
        [(17.4401, 78.3489), (17.4319, 78.4073), (17.4504, 78.3808)], precision=6
    )
    seen_costings: list[str] = []
    seen_keys: list[str] = []

    def valhalla_handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content.decode("utf-8"))
        seen_costings.append(body["costing"])
        if "api_key" in request.url.params:
            seen_keys.append(request.url.params["api_key"])
        return httpx.Response(
            200,
            json={
                "trip": {
                    "summary": {"length": 5.2, "time": 600.0},
                    "legs": [
                        {
                            "shape": shape,
                            "maneuvers": [
                                {
                                    "instruction": "Head east on ISB Road",
                                    "length": 5.2,
                                    "time": 600.0,
                                    "street_names": ["ISB Road"],
                                }
                            ],
                        }
                    ],
                },
                "alternates": [
                    {
                        "trip": {
                            "summary": {"length": 6.4, "time": 720.0},
                            "legs": [{"shape": alt_shape, "maneuvers": []}],
                        }
                    }
                ],
            },
        )

    secret = "server-only-stadia-key"
    app = create_app(
        _make_settings(tmp_path, stadia_api_key=secret),
        routing_transport=httpx.MockTransport(valhalla_handler),
    )
    client = TestClient(app)
    payload = {
        "origin": {"lat": 17.4401, "lng": 78.3489},
        "destination": {"lat": 17.4504, "lng": 78.3808},
        "origin_label": "Gachibowli",
        "destination_label": "HITEC City",
        "mode": "truck",
        "max_alternatives": 2,
    }
    res = client.post("/api/v1/alternatives", json=payload)
    assert res.status_code == 200
    assert secret not in res.text
    assert seen_costings == ["truck"]
    assert seen_keys == [secret]

    data = res.json()
    assert data["primary_provider"] == "stadia_valhalla"
    assert len(data["routes"]) == 2
    assert data["routes"][0]["costing_used"] == "truck"
    assert data["routes"][0]["traffic_mode"] == "simulated_bpr"
    assert len(data["routes"][0]["segments"]) >= 1
    assert data["routes"][1]["overlap_with_primary_pct"] < 100.0
    assert data["request_id"] is not None

    # OSRM fallback when Valhalla/Stadia are unconfigured
    def osrm_handler(_: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={
                "routes": [
                    {
                        "distance": 4900.0,
                        "duration": 540.0,
                        "geometry": {
                            "coordinates": [[78.3489, 17.4401], [78.3808, 17.4504]]
                        },
                        "legs": [{"steps": []}],
                    }
                ]
            },
        )

    osrm_app = create_app(
        _make_settings(tmp_path / "osrm"),
        routing_transport=httpx.MockTransport(osrm_handler),
    )
    osrm_client = TestClient(osrm_app)
    osrm_res = osrm_client.post("/api/v1/route", json={**payload, "mode": "motorcycle"})
    assert osrm_res.status_code == 200
    osrm_data = osrm_res.json()
    assert osrm_data["primary_provider"] == "osrm_public"
    assert osrm_data["routes"][0]["costing_note"] is not None

    # Local Hyderabad graph offline fallback returns real multi-vertex road geometry
    local_res = osrm_client.post(
        "/api/v1/alternatives",
        json={**payload, "mode": "car", "prefer_local_graph": True},
    )
    assert local_res.status_code == 200
    local_data = local_res.json()
    assert local_data["primary_provider"] == "hyderabad_osmnx_graph"
    assert len(local_data["routes"]) >= 2
    assert len(local_data["routes"][0]["geometry"]) > 5

    # Invalid coordinates rejected by Pydantic
    bad_coord = osrm_client.post(
        "/api/v1/route",
        json={"origin": {"lat": 120.0, "lng": 78.0}, "destination": {"lat": 17.4, "lng": 78.3}},
    )
    assert bad_coord.status_code == 422


def test_walk_routes_use_pedestrian_valhalla_without_driving_fallbacks(tmp_path: Path) -> None:
    shape = _encode_polyline(
        [(17.4401, 78.3489), (17.4452, 78.3654), (17.4504, 78.3808)]
    )
    seen_requests: list[tuple[str, str, str | None]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen_requests.append(
            (request.url.host, request.url.path, request.url.params.get("api_key"))
        )
        if request.url.host != "api.stadiamaps.com":
            return httpx.Response(500, text="Unexpected vehicle-only provider request")

        body = json.loads(request.content.decode("utf-8"))
        assert body["costing"] == "pedestrian"
        return httpx.Response(
            200,
            json={
                "trip": {
                    "summary": {"length": 1.5, "time": 900.0},
                    "legs": [
                        {
                            "shape": shape,
                            "maneuvers": [
                                {
                                    "instruction": "Walk east on a pedestrian path",
                                    "length": 0.75,
                                    "time": 450.0,
                                },
                                {
                                    "instruction": "Continue to your destination",
                                    "length": 0.75,
                                    "time": 450.0,
                                },
                            ],
                        }
                    ],
                }
            },
        )

    app = create_app(
        _make_settings(
            tmp_path,
            tomtom_api_key="tomtom-server-key",
            stadia_api_key="stadia-server-key",
        ),
        routing_transport=httpx.MockTransport(handler),
    )
    client = TestClient(app)
    response = client.post(
        "/api/v1/alternatives",
        json={
            "origin": {"lat": 17.4401, "lng": 78.3489},
            "destination": {"lat": 17.4504, "lng": 78.3808},
            "mode": "walk",
            "max_alternatives": 0,
        },
    )

    assert response.status_code == 200
    result = response.json()
    assert result["mode"] == "walk"
    assert result["primary_provider"] == "stadia_valhalla"
    assert result["routes"][0]["costing_used"] == "pedestrian"
    assert result["routes"][0]["duration_min"] == 15.0
    assert result["routes"][0]["delay_min"] == 0.0
    assert result["routes"][0]["co2_kg"] == 0.0
    assert (
        "pedestrian access depends on provider map data"
        in result["routes"][0]["warnings"][0].lower()
    )
    assert ("api.stadiamaps.com", "/route/v1", "stadia-server-key") in seen_requests
    assert not any(
        host == "tomtom.example.test" and path.startswith("/routing/1/calculateRoute/")
        for host, path, _ in seen_requests
    )
    assert not any(host == "osrm.example.test" for host, _, _ in seen_requests)


def test_walk_routes_fail_clearly_without_pedestrian_provider(tmp_path: Path) -> None:
    seen_requests: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen_requests.append(request.url.host)
        return httpx.Response(500)

    app = create_app(
        _make_settings(tmp_path, tomtom_api_key="tomtom-server-key"),
        routing_transport=httpx.MockTransport(handler),
    )
    client = TestClient(app)
    payload = {
        "origin": {"lat": 17.4401, "lng": 78.3489},
        "destination": {"lat": 17.4504, "lng": 78.3808},
        "mode": "walk",
    }

    unavailable = client.post("/api/v1/route", json=payload)
    assert unavailable.status_code == 503
    assert "configure a valhalla provider" in unavailable.json()["detail"].lower()
    assert seen_requests == []

    offline = client.post(
        "/api/v1/route",
        json={**payload, "prefer_local_graph": True},
    )
    assert offline.status_code == 400
    assert "disable local graph mode" in offline.json()["detail"].lower()


def test_simulation_and_incident_crud_affect_bpr_metrics(tmp_path: Path) -> None:
    app = create_app(_make_settings(tmp_path))
    client = TestClient(app)

    base = client.get("/api/v1/simulate", params={"network_id": "hyderabad"}).json()
    assert base["traffic_mode"] == "simulated_bpr"
    assert len(base["trend_24h"]) == 24
    assert sum(s["count"] for s in base["condition_split"]) == base["link_count"]

    # Shifting to quiet 03:00 lowers mean V/C; heavy rain at 17:30 raises mean V/C
    night = client.post("/api/v1/simulate", json={"hour": 3.0, "weather_preset": "clear"}).json()
    storm = client.post(
        "/api/v1/simulate", json={"hour": 17.5, "weather_preset": "heavy_rain"}
    ).json()
    assert night["mean_vc"] < base["mean_vc"]
    assert storm["mean_vc"] > base["mean_vc"]

    # Invalid link ID rejected with 404
    bad_inc = client.post(
        "/api/v1/incidents",
        json={
            "network_id": "hyderabad",
            "link_id": "nonexistent-edge",
            "label": "Test closure",
            "capacity_multiplier": 0.3,
        },
    )
    assert bad_inc.status_code == 404

    # Add real incident and verify segments flag it
    hyd = load_network("hyderabad")
    target_link = hyd.links[0].id
    created = client.post(
        "/api/v1/incidents",
        json={
            "network_id": "hyderabad",
            "link_id": target_link,
            "label": "Lane closure",
            "incident_type": "lane_closure",
            "capacity_multiplier": 0.25,
        },
    )
    assert created.status_code == 201
    inc_id = created.json()["incident"]["id"]

    snap = client.get(
        "/api/v1/simulate",
        params={"network_id": "hyderabad", "include_segments": "true", "max_segments": 200},
    ).json()
    assert any(seg["link_id"] == target_link and seg["has_incident"] for seg in snap["segments"])

    post_snap = client.post(
        "/api/v1/simulate",
        params={"network_id": "hyderabad", "include_segments": "true", "max_segments": 120},
        json={"demand_multiplier": 1.3},
    ).json()
    assert len(post_snap["segments"]) == 120

    assert client.delete(f"/api/v1/incidents/{inc_id}").status_code == 200
    assert client.delete(f"/api/v1/incidents/{inc_id}").status_code == 404
    assert client.get("/api/v1/incidents").json()["count"] == 0


def test_benchmark_determinism_ci_and_sqlite_analytics(tmp_path: Path) -> None:
    app = create_app(_make_settings(tmp_path))
    client = TestClient(app)

    req = {
        "network_id": "sioux_falls",
        "solvers": ["DIJKSTRA", "ASTAR", "CGA", "QIGA", "QUBO"],
        "fleet_size": 16,
        "demand_scale": 1.2,
        "k_paths": 3,
        "seed": 42,
        "repeats": 2,
        "pop_size": 10,
        "max_generations": 10,
        "qubo_steps": 120,
        "qubo_reads": 1,
    }
    r1 = client.post("/api/v1/benchmark", json=req)
    r2 = client.post("/api/v1/benchmark", json=req)
    assert r1.status_code == 200
    assert r2.status_code == 200

    d1, d2 = r1.json(), r2.json()
    assert d1["coordinate_system"] == "schematic"
    assert d1["qubo_size"]["num_variables"] == 16 * 3
    assert len(d1["leaderboard"]) == 5

    # Exact determinism across repeated API calls with same seed
    lb1 = {e["algorithm"]: (e["tstt_mean"], e["tstt_ci95"]) for e in d1["leaderboard"]}
    lb2 = {e["algorithm"]: (e["tstt_mean"], e["tstt_ci95"]) for e in d2["leaderboard"]}
    assert lb1 == lb2

    # Stored in SQLite and aggregated honestly in /runs & /analytics/summary
    runs = client.get("/api/v1/runs").json()
    assert len(runs["benchmark_runs"]) == 2
    detail = client.get(f"/api/v1/runs/{d1['run_id']}")
    assert detail.status_code == 200
    assert detail.json()["seed"] == 42
    assert client.get("/api/v1/runs/99999").status_code == 404

    summary = client.get("/api/v1/analytics/summary").json()
    assert summary["total_benchmark_runs"] == 2
    assert "bpr_travel_time" in summary["formulas"]
    assert "ci_95" in summary["formulas"]

    # Pydantic validation catches bad fleet_size
    assert client.post("/api/v1/benchmark", json={"fleet_size": 1}).status_code == 422
