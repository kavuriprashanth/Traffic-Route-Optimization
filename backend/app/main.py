"""Meridian FastAPI v1 application.

All routing/geocoding API keys stay server-side. Traffic is explicitly labeled
``simulated_bpr`` and all solvers execute classically on CPU (``classical_cpu``).
"""

from __future__ import annotations

import httpx
from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware

from app.config import Settings, load_settings
from app.schemas import (
    WEATHER_PRESET_FACTORS,
    BenchmarkRequest,
    GeocodeResponse,
    IncidentCreateRequest,
    RouteRequest,
    RouteResponse,
    SimulateUpdateRequest,
)
from app.services.benchmark_service import execute_benchmark
from app.services.geocoding_proxy import GeocodingError, GeocodingProxy
from app.services.routing_proxy import RoutingProxy, RoutingUnavailableError
from app.services.tomtom.client import TomTomClient
from app.services.tomtom.live_manager import LiveTrafficManager
from app.services.traffic_state import TrafficStateManager
from app.storage import RunStore
from graph.loader import SUPPORTED_NETWORKS, load_network


def create_app(
    settings: Settings | None = None,
    *,
    routing_transport: httpx.BaseTransport | None = None,
    geocoding_transport: httpx.BaseTransport | None = None,
    tomtom_transport: httpx.BaseTransport | None = None,
) -> FastAPI:
    cfg = settings or load_settings()
    traffic_manager = TrafficStateManager()
    run_store = RunStore(cfg.db_path)
    tomtom_client = TomTomClient(cfg, transport=tomtom_transport or routing_transport)
    live_manager = LiveTrafficManager(cfg, tomtom_client, traffic_manager, run_store)
    routing_proxy = RoutingProxy(
        cfg,
        traffic_manager,
        transport=routing_transport,
        tomtom_client=tomtom_client,
        live_incidents_provider=lambda: live_manager.incidents.fetch_incidents(
            force_refresh=False, max_items=150
        ),
    )
    geocoding_proxy = GeocodingProxy(cfg, transport=geocoding_transport)

    app = FastAPI(
        title="Meridian API",
        version=cfg.app_version,
        description=(
            "Route decision-support and reproducible traffic optimization API. "
            "Traffic congestion is **simulated (BPR model)** unless a real feed is connected. "
            "**QIGA and QUBO run classically on CPU** — no quantum hardware is implied."
        ),
        openapi_tags=[
            {"name": "system", "description": "Health and shared network metadata"},
            {"name": "routing", "description": "Valhalla/Stadia/OSRM geometry proxy & BPR overlay"},
            {"name": "traffic", "description": "Simulated BPR state and incident CRUD"},
            {"name": "lab", "description": "Reproducible algorithm benchmarks & comparisons"},
            {"name": "analytics", "description": "SQLite run history and formula-backed summaries"},
        ],
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=cfg.allowed_origins,
        allow_credentials=False,
        allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
        allow_headers=["*"],
    )

    # Expose services on app.state for clean testability.
    app.state.settings = cfg
    app.state.traffic_manager = traffic_manager
    app.state.live_manager = live_manager
    app.state.routing_proxy = routing_proxy
    app.state.geocoding_proxy = geocoding_proxy
    app.state.run_store = run_store

    def _health_payload() -> dict:
        networks = {nid: load_network(nid).summary() for nid in SUPPORTED_NETWORKS}
        return {
            "status": "healthy",
            "service": "meridian-api",
            "version": cfg.app_version,
            "traffic_mode": "live_tomtom" if tomtom_client.is_configured else "simulated_bpr",
            "execution_mode": "classical_cpu",
            "providers_configured": {
                "tomtom_live": tomtom_client.is_configured,
                "valhalla_self_hosted": bool(cfg.valhalla_url),
                "stadia_valhalla": bool(cfg.stadia_api_key),
                "osrm_fallback": bool(cfg.osrm_url),
                "local_hyderabad_graph": True,
            },
            "refresh_seconds": cfg.traffic_refresh_seconds,
            "networks": {
                nid: {
                    "coordinate_system": info["coordinate_system"],
                    "node_count": info["node_count"],
                    "link_count": info["link_count"],
                }
                for nid, info in networks.items()
            },
        }

    @app.api_route("/", methods=["GET", "HEAD"], tags=["system"], summary="Service root metadata")
    def root_info() -> dict:
        return {
            "service": "meridian-api",
            "version": cfg.app_version,
            "status": "healthy",
            "health": "/api/v1/health",
            "docs": "/docs",
            "traffic_mode": "simulated_bpr",
            "execution_mode": "classical_cpu",
        }

    @app.get("/health", tags=["system"], summary="Top-level health alias")
    def health_root() -> dict:
        return _health_payload()

    @app.get("/api/v1/health", tags=["system"], summary="Versioned API health check")
    def health_v1() -> dict:
        return _health_payload()

    @app.get("/api/v1/networks", tags=["system"], summary="List shared road networks")
    def list_networks() -> dict:
        return {
            "networks": [load_network(nid).summary() for nid in SUPPORTED_NETWORKS],
        }

    @app.get(
        "/api/v1/networks/{network_id}",
        tags=["system"],
        summary="Get network nodes, links, and hubs",
    )
    def get_network(network_id: str) -> dict:
        try:
            net = load_network(network_id)
        except ValueError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc

        return {
            **net.summary(),
            "nodes": [
                {
                    "id": n.id,
                    "x": n.x,
                    "y": n.y,
                    "lat": n.lat,
                    "lng": n.lng,
                    "label": n.label,
                    "is_zone": n.is_zone,
                }
                for n in net.nodes.values()
            ],
            "links": [
                {
                    "id": lnk.id,
                    "from": lnk.from_node,
                    "to": lnk.to_node,
                    "length_km": lnk.length_km,
                    "free_flow_time_min": lnk.free_flow_time_min,
                    "capacity": lnk.capacity,
                    "bpr_b": lnk.bpr_b,
                    "bpr_power": lnk.bpr_power,
                    "highway": lnk.highway,
                    "name": lnk.name,
                }
                for lnk in (net.links if net.coordinate_system == "schematic" else [])
            ],
            "hubs": [
                {
                    "id": h.id,
                    "name": h.name,
                    "short_name": h.short_name,
                    "type": h.hub_type,
                    "lat": h.lat,
                    "lng": h.lng,
                    "node_id": h.node_id,
                    "snap_distance_m": h.snap_distance_m,
                }
                for h in net.hubs
            ],
        }

    @app.get(
        "/api/v1/geocode",
        response_model=GeocodeResponse,
        tags=["routing"],
        summary="Search places via local hubs and rate-limited cached Nominatim proxy",
    )
    def geocode(
        q: str = Query(..., min_length=1, max_length=120, description="Search query"),
        limit: int = Query(default=6, ge=1, le=10),
    ) -> GeocodeResponse:
        try:
            return geocoding_proxy.search(q, limit=limit)
        except GeocodingError as exc:
            raise HTTPException(status_code=502, detail=str(exc)) from exc

    def _run_route(req: RouteRequest) -> RouteResponse:
        try:
            resp = routing_proxy.compute_routes(req)
        except RoutingUnavailableError as exc:
            raise HTTPException(status_code=503, detail=str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        except Exception as exc:
            raise HTTPException(status_code=502, detail=f"Routing failed: {exc}") from exc

        if resp.routes:
            prim = resp.routes[0]
            resp.request_id = run_store.save_route_request(
                origin_label=req.origin_label,
                destination_label=req.destination_label,
                origin_lat=req.origin.lat,
                origin_lng=req.origin.lng,
                dest_lat=req.destination.lat,
                dest_lng=req.destination.lng,
                mode=req.mode,
                provider=prim.provider,
                distance_km=prim.distance_km,
                duration_min=prim.duration_min,
                delay_min=prim.delay_min,
                co2_kg=prim.co2_kg,
                mean_vc=prim.mean_vc,
                max_vc=prim.max_vc,
                hour=resp.simulation_hour,
            )
        return resp

    @app.post(
        "/api/v1/route",
        response_model=RouteResponse,
        tags=["routing"],
        summary="Compute primary route and optional alternatives with simulated BPR congestion",
    )
    def compute_route(req: RouteRequest) -> RouteResponse:
        return _run_route(req)

    @app.post(
        "/api/v1/alternatives",
        response_model=RouteResponse,
        tags=["routing"],
        summary="Compute 2-3 distinct alternative routes with overlap percentages",
    )
    def compute_alternatives(req: RouteRequest) -> RouteResponse:
        alt_req = req.model_copy(update={"max_alternatives": max(2, req.max_alternatives)})
        return _run_route(alt_req)

    @app.get(
        "/api/v1/live/status",
        tags=["traffic"],
        summary="Live traffic provider connection status (never exposes secrets)",
    )
    def live_status() -> dict:
        return live_manager.get_status()

    @app.get(
        "/api/v1/live/traffic",
        tags=["traffic"],
        summary="Combined TomTom live flow/incidents, modelled BPR summary, and source tags",
    )
    def live_traffic() -> dict:
        return live_manager.get_live_snapshot(force_refresh=False)

    @app.post(
        "/api/v1/live/refresh",
        tags=["traffic"],
        summary="Manually refresh TomTom live traffic observations (short cooldown enforced)",
    )
    def live_refresh() -> dict:
        return live_manager.get_live_snapshot(force_refresh=True)

    @app.get(
        "/api/v1/simulate",
        tags=["traffic"],
        summary="Get current simulated BPR traffic snapshot",
    )
    def get_simulation(
        network_id: str = Query(default="hyderabad"),
        include_segments: bool = Query(default=False),
        max_segments: int = Query(default=1000, ge=50, le=3000),
    ) -> dict:
        if network_id not in SUPPORTED_NETWORKS:
            raise HTTPException(
                status_code=404,
                detail=f"Unsupported network_id {network_id!r}. Expected {SUPPORTED_NETWORKS}.",
            )
        return traffic_manager.get_snapshot(
            network_id=network_id,
            include_segments=include_segments,
            max_segments=max_segments,
        )

    @app.post(
        "/api/v1/simulate",
        tags=["traffic"],
        summary="Update simulation time-of-day, weather, or demand multiplier",
    )
    def update_simulation(
        req: SimulateUpdateRequest,
        network_id: str = Query(default="hyderabad"),
        include_segments: bool = Query(default=False),
        max_segments: int = Query(default=1000, ge=50, le=3000),
    ) -> dict:
        if network_id not in SUPPORTED_NETWORKS:
            raise HTTPException(status_code=404, detail=f"Unsupported network_id {network_id!r}.")
        weather_val = req.weather_factor
        if weather_val is None and req.weather_preset is not None:
            weather_val = WEATHER_PRESET_FACTORS[req.weather_preset]
        traffic_manager.update(
            hour=req.hour,
            weather_factor=weather_val,
            demand_multiplier=req.demand_multiplier,
        )
        return traffic_manager.get_snapshot(
            network_id=network_id,
            include_segments=include_segments,
            max_segments=max_segments,
        )

    @app.get("/api/v1/incidents", tags=["traffic"], summary="List active incidents")
    def list_incidents(network_id: str | None = Query(default=None)) -> dict:
        if network_id is not None and network_id not in SUPPORTED_NETWORKS:
            raise HTTPException(status_code=404, detail=f"Unsupported network_id {network_id!r}.")
        items = traffic_manager.list_incidents(network_id=network_id)
        return {
            "traffic_mode": "simulated_bpr",
            "count": len(items),
            "incidents": items,
        }

    @app.post("/api/v1/incidents", status_code=201, tags=["traffic"], summary="Add an incident")
    def create_incident(req: IncidentCreateRequest) -> dict:
        try:
            rec = traffic_manager.add_incident(
                network_id=req.network_id,
                link_id=req.link_id,
                label=req.label,
                incident_type=req.incident_type,
                capacity_multiplier=req.capacity_multiplier,
            )
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        return {"status": "created", "incident": rec.to_dict()}

    @app.delete(
        "/api/v1/incidents/{incident_id}",
        tags=["traffic"],
        summary="Clear a single incident by ID",
    )
    def delete_incident(incident_id: str) -> dict:
        if not traffic_manager.delete_incident(incident_id):
            raise HTTPException(status_code=404, detail=f"Incident {incident_id!r} not found.")
        return {"status": "cleared", "id": incident_id}

    @app.delete("/api/v1/incidents", tags=["traffic"], summary="Clear all active incidents")
    def clear_incidents(network_id: str | None = Query(default=None)) -> dict:
        cleared = traffic_manager.clear_incidents(network_id=network_id)
        return {"status": "cleared", "cleared_count": cleared}

    def _run_benchmark_and_store(req: BenchmarkRequest) -> dict:
        try:
            result = execute_benchmark(req, traffic_manager)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        run_id = run_store.save_benchmark_run(result)
        result["run_id"] = run_id
        return result

    @app.post(
        "/api/v1/benchmark",
        tags=["lab"],
        summary="Run reproducible algorithm benchmark with optional repeats and 95% CI",
    )
    def run_benchmark(req: BenchmarkRequest) -> dict:
        return _run_benchmark_and_store(req)

    @app.post(
        "/api/v1/compare",
        tags=["lab"],
        summary="Run single-scenario solver comparison against Frank-Wolfe SO lower bound",
    )
    def run_comparison(req: BenchmarkRequest) -> dict:
        return _run_benchmark_and_store(req.model_copy(update={"repeats": 1}))

    @app.get("/api/v1/runs", tags=["analytics"], summary="List stored benchmark runs and routes")
    def list_runs(limit: int = Query(default=25, ge=1, le=100)) -> dict:
        return {
            "benchmark_runs": run_store.list_benchmark_runs(limit=limit),
            "route_requests": run_store.list_route_requests(limit=limit),
        }

    @app.get(
        "/api/v1/runs/{run_id}",
        tags=["analytics"],
        summary="Fetch stored benchmark run payload by ID",
    )
    def get_run(run_id: int) -> dict:
        found = run_store.get_benchmark_run(run_id)
        if found is None:
            raise HTTPException(status_code=404, detail=f"Run {run_id} not found.")
        return found

    @app.get(
        "/api/v1/analytics/summary",
        tags=["analytics"],
        summary="Aggregate metrics across stored runs with documented formulas",
    )
    def get_analytics_summary() -> dict:
        return run_store.analytics_summary()

    return app


app = create_app()
