"""
FastAPI entrypoint for Quantum-Inspired Intelligent Traffic Route Optimization API.
Provides REST endpoints for graph-based route optimization, multi-algorithm benchmarks,
simulated network state, incident toggling, and deterministic travel-time estimation.
"""
from contextlib import asynccontextmanager
import logging
import os
import sys
import threading
import time
from typing import Optional

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from traffic_network import TrafficNetwork
from qga import run_qga
from qubo_annealing import run_qubo
from classical_ga import run_classical_ga, run_dijkstra
from algorithms.dijkstra import dijkstra_shortest_path
from algorithms.astar import astar_shortest_path
from algorithms.qiga import qiga_optimize
from traffic.simulator import TrafficSimulator
from ml.predict import predict_travel_time


logger = logging.getLogger("traffic_api")
if not logger.handlers:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")

_raw_origins = os.getenv("ALLOWED_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173")
_allowed_origins = [origin.strip() for origin in _raw_origins.split(",") if origin.strip()]
_debug_mode = os.getenv("DEBUG", "false").strip().lower() in ("1", "true", "yes")


@asynccontextmanager
async def lifespan(_app: FastAPI):
    logger.info(
        "Starting Traffic Optimization API (debug=%s, origins=%s, nodes=%d, links=%d)",
        _debug_mode,
        _allowed_origins,
        len(active_network.nodes),
        len(active_network.links),
    )
    if "*" in _allowed_origins:
        logger.warning("CORS ALLOWED_ORIGINS contains '*' — restrict origins in production deployments.")
    yield
    with _state_lock:
        active_network.clear_cache()


app = FastAPI(
    title="Quantum-Inspired Intelligent Traffic Route Optimization API",
    description="Graph optimization service providing Dijkstra, A*, Classical GA, QIGA, QUBO, BPR simulation, and deterministic travel-time estimation.",
    version="1.0.0",
    lifespan=lifespan
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=_allowed_origins,
    allow_credentials=False,
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type", "Accept"],
)


@app.exception_handler(Exception)
async def global_exception_handler(_request: Request, exc: Exception):
    logger.exception("Unhandled optimization API error: %s", exc)
    return JSONResponse(
        status_code=500,
        content={
            "error_code": "backend_exception",
            "detail": "Internal optimization engine error. Please verify request parameters."
        }
    )


# Shared state protected by micro-lock ONLY during reads/writes; heavy solves run on isolated snapshots
_state_lock = threading.Lock()
active_network = TrafficNetwork(name="Sioux Falls Benchmark Network")
traffic_simulator = TrafficSimulator(time_of_day=8.5, day_type="weekday")


def _snapshot_network() -> TrafficNetwork:
    """Creates an isolated, thread-safe network snapshot so concurrent requests do not serialize."""
    with _state_lock:
        snap = TrafficNetwork(
            name=active_network.name,
            assignment_interval_hours=active_network.assignment_interval_hours,
        )
        snap.weather_factor = active_network.weather_factor
        snap.incidents = dict(active_network.incidents)
        if not active_network.nodes:
            snap.nodes = []
            snap.links = []
            snap._link_map = {}
            snap._adj = {}
        return snap


class OptimizationWeights(BaseModel):
    timeWeight: float = Field(default=0.35, ge=0.0, le=1.0)
    congestionWeight: float = Field(default=0.30, ge=0.0, le=1.0)
    distanceWeight: float = Field(default=0.15, ge=0.0, le=1.0)
    fuelWeight: float = Field(default=0.10, ge=0.0, le=1.0)
    emissionsWeight: float = Field(default=0.10, ge=0.0, le=1.0)


class RouteOptimizeRequest(BaseModel):
    origin: str = Field(min_length=1, description="Origin node identifier")
    destination: str = Field(min_length=1, description="Destination node identifier")
    algorithm: Optional[str] = Field(default="QGA", description="Algorithm: QGA, QUBO, CGA, DIJKSTRA, ASTAR, or ALL")
    weights: Optional[OptimizationWeights] = Field(default_factory=OptimizationWeights)
    seed: Optional[int] = Field(default=None, description="Optional random seed for reproducibility")


class BenchmarkRequest(BaseModel):
    num_vehicles: int = Field(default=60, ge=5, le=500, description="Fleet vehicle load")
    max_steps: int = Field(default=30, ge=5, le=100)
    pop_size: int = Field(default=20, ge=5, le=50)
    seed: Optional[int] = Field(default=None)


class IncidentToggleRequest(BaseModel):
    link_id: str = Field(min_length=1)
    capacity_multiplier: float = Field(default=0.15, ge=0.05, le=1.0)


class FeaturePredictionRequest(BaseModel):
    distance: float = Field(default=2.5, gt=0.0, le=2000.0)
    speed_limit: float = Field(default=50.0, gt=0.0, le=160.0)
    capacity: float = Field(default=2000.0, gt=0.0, le=20000.0)
    time_of_day: float = Field(default=8.5, ge=0.0, le=24.0)
    weather_factor: float = Field(default=1.0, ge=0.4, le=1.0)


def _parse_node_id(raw_id: str) -> object:
    trimmed = raw_id.strip()
    if trimmed.isdigit():
        return int(trimmed)
    return trimmed


@app.get("/")
def root():
    return {
        "status": "online",
        "service": "Quantum-Inspired Intelligent Traffic Route Optimization",
        "version": "1.0.0",
        "endpoints": [
            "/health",
            "/traffic/network",
            "/routes/optimize",
            "/benchmark/run",
            "/incidents/toggle",
            "/ml/predict"
        ]
    }


@app.get("/health")
def health():
    with _state_lock:
        nodes_count = len(active_network.nodes)
        links_count = len(active_network.links)
        net_name = active_network.name
    return {
        "status": "healthy" if nodes_count > 0 else "degraded",
        "network_name": net_name,
        "nodes_count": nodes_count,
        "links_count": links_count
    }


@app.get("/traffic/network")
def get_network_status():
    """
    Returns current simulated network topology, active incidents, and BPR link flows.
    """
    with _state_lock:
        if not active_network.nodes:
            raise HTTPException(status_code=503, detail="Active traffic network is empty.")
        traffic_simulator.incidents = dict(active_network.incidents)
        flow_sim = traffic_simulator.simulate_network_flow(active_network)
        return {
            "network_name": active_network.name,
            "data_mode": "simulated",
            "nodes": list(active_network.nodes),
            "links": list(active_network.links),
            "incidents": dict(active_network.incidents),
            "weather_factor": active_network.weather_factor,
            "simulation": flow_sim
        }


@app.post("/routes/optimize")
def optimize_route(req: RouteOptimizeRequest):
    """
    Computes optimal traffic route on the graph network using requested solver(s).
    Rejects invalid or unreachable nodes explicitly without silent substitution.
    """
    algo = (req.algorithm or "QGA").upper()
    valid_algos = {"QGA", "QIGA", "QUBO", "CGA", "DIJKSTRA", "ASTAR", "ALL"}
    if algo not in valid_algos:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported algorithm '{req.algorithm}'. Expected one of: {sorted(valid_algos)}"
        )

    orig = _parse_node_id(req.origin)
    dest = _parse_node_id(req.destination)
    weights_dict = req.weights.model_dump() if req.weights else {}

    net_snapshot = _snapshot_network()
    if not net_snapshot.nodes:
        raise HTTPException(status_code=503, detail="Active traffic network has no nodes loaded.")
    if orig not in net_snapshot.nodes:
        raise HTTPException(status_code=400, detail=f"Origin node '{req.origin}' does not exist in {net_snapshot.name}.")
    if dest not in net_snapshot.nodes:
        raise HTTPException(status_code=400, detail=f"Destination node '{req.destination}' does not exist in {net_snapshot.name}.")

    results = {}

    if algo in ["DIJKSTRA", "ALL"]:
        t0 = time.perf_counter()
        d_res = dijkstra_shortest_path(net_snapshot, orig, dest, weight_key="effective_t0")
        if d_res["status"] != "success":
            raise HTTPException(status_code=422, detail=f"Dijkstra could not find path from {orig} to {dest} ({d_res['status']}).")
        results["DIJKSTRA"] = {
            "algorithm": "DIJKSTRA",
            "name": "Classical Dijkstra (Shortest Effective Time)",
            "type": "Exact Shortest Path",
            "path": d_res["path"],
            "edges": d_res["edges"],
            "travelTimeMins": d_res["cost"],
            "distanceKm": d_res["distance"],
            "computeTimeMs": round((time.perf_counter() - t0) * 1000, 2)
        }

    if algo in ["ASTAR", "ALL"]:
        t0 = time.perf_counter()
        a_res = astar_shortest_path(net_snapshot, orig, dest, weight_key="effective_t0")
        if a_res["status"] != "success":
            raise HTTPException(status_code=422, detail=f"A* could not find path from {orig} to {dest} ({a_res['status']}).")
        results["ASTAR"] = {
            "algorithm": "ASTAR",
            "name": "A* Heuristic Search",
            "type": "Heuristic Optimal Path",
            "path": a_res["path"],
            "edges": a_res["edges"],
            "travelTimeMins": a_res["cost"],
            "distanceKm": a_res["distance"],
            "computeTimeMs": round((time.perf_counter() - t0) * 1000, 2)
        }

    if algo in ["QGA", "QIGA", "ALL"]:
        t0 = time.perf_counter()
        q_res = qiga_optimize(
            net_snapshot,
            orig,
            dest,
            weights=weights_dict,
            pop_size=20,
            max_generations=25,
            seed=req.seed
        )
        if q_res["status"] != "success" or not q_res.get("best_route"):
            raise HTTPException(status_code=422, detail=f"QIGA could not find valid path from {orig} to {dest} ({q_res['status']}).")
        best_r = q_res["best_route"]
        m = q_res["metrics"]
        results["QGA"] = {
            "algorithm": "QGA",
            "name": "Quantum-Inspired Genetic Algorithm (QGA)",
            "type": "Weighted Multi-Objective QGA Route",
            "path": best_r.get("nodes", []),
            "edges": best_r.get("link_ids", []),
            "travelTimeMins": m["travelTimeMins"],
            "distanceKm": m["distanceKm"],
            "maxVcRatio": m["maxVcRatio"],
            "fuelLitres": m["fuelLitres"],
            "co2Kg": m["co2Kg"],
            "fitness": q_res["fitness"],
            "history": q_res["history"],
            "computeTimeMs": round((time.perf_counter() - t0) * 1000, 2)
        }

    if algo in ["QUBO", "ALL"]:
        t0 = time.perf_counter()
        single_trip = [{"id": 0, "origin": orig, "dest": dest}]
        qubo_res = run_qubo(net_snapshot, single_trip, max_steps=30, seed=req.seed)
        if not qubo_res or qubo_res.get("status") != "success" or not qubo_res.get("best_routes"):
            raise HTTPException(status_code=422, detail=f"QUBO could not find valid path from {orig} to {dest}.")
        first_route = qubo_res["best_routes"][0]
        results["QUBO"] = {
            "algorithm": "QUBO",
            "name": "Simulated Quantum Annealing (QUBO)",
            "type": "Classical Transverse-Field Annealing",
            "path": first_route.get("nodes", []),
            "edges": first_route.get("link_ids", []),
            "travelTimeMins": qubo_res["metrics"]["avg_travel_time"],
            "distanceKm": first_route.get("distance", qubo_res["metrics"]["total_distance_km"]),
            "computeTimeMs": round((time.perf_counter() - t0) * 1000, 2)
        }

    if algo == "CGA":
        t0 = time.perf_counter()
        single_trip = [{"id": 0, "origin": orig, "dest": dest}]
        cga_res = run_classical_ga(net_snapshot, single_trip, pop_size=20, max_generations=25, seed=req.seed)
        if not cga_res or cga_res.get("status") != "success" or not cga_res.get("best_routes"):
            raise HTTPException(status_code=422, detail=f"Classical GA could not find valid path from {orig} to {dest}.")
        first_route = cga_res["best_routes"][0]
        results["CGA"] = {
            "algorithm": "CGA",
            "name": "Classical Genetic Algorithm",
            "type": "Classical Evolutionary Route",
            "path": first_route.get("nodes", []),
            "edges": first_route.get("link_ids", []),
            "travelTimeMins": cga_res["metrics"]["avg_travel_time"],
            "distanceKm": first_route.get("distance", cga_res["metrics"]["total_distance_km"]),
            "computeTimeMs": round((time.perf_counter() - t0) * 1000, 2)
        }

    primary_key = "QGA" if "QGA" in results else list(results.keys())[0]
    return {
        "origin": orig,
        "destination": dest,
        "network": net_snapshot.name,
        "primary_result": results.get(primary_key),
        "comparison": results,
        "weights_used": weights_dict
    }


@app.post("/benchmark/run")
def run_benchmark_endpoint(req: BenchmarkRequest):
    """
    Executes comparative multi-algorithm benchmark on the same network and OD trips.
    """
    net_snapshot = _snapshot_network()
    if not net_snapshot.nodes:
        raise HTTPException(status_code=503, detail="Active traffic network is empty.")

    num_vehicles = req.num_vehicles
    nodes = net_snapshot.nodes
    trips = []
    for i in range(num_vehicles):
        orig = nodes[(i * 3 + 1) % len(nodes)]
        dest = nodes[(i * 3 + 7) % len(nodes)]
        trips.append({"id": i, "origin": orig, "dest": dest})

    results = []

    t0 = time.perf_counter()
    res_dijkstra = run_dijkstra(net_snapshot, trips)
    t_dijkstra = round((time.perf_counter() - t0) * 1000, 2)
    results.append({
        "algorithm": "DIJKSTRA",
        "name": "Dijkstra (Greedy Shortest Path)",
        "type": "Exact Shortest Path",
        "isQuantumInspired": False,
        "metrics": res_dijkstra["metrics"],
        "runtimeMs": t_dijkstra
    })

    t0 = time.perf_counter()
    res_cga = run_classical_ga(net_snapshot, trips, pop_size=req.pop_size, max_generations=req.max_steps, seed=req.seed)
    t_cga = round((time.perf_counter() - t0) * 1000, 2)
    if not res_cga or res_cga.get("status") != "success":
        raise HTTPException(status_code=422, detail="Classical GA benchmark failed on disconnected trips.")
    results.append({
        "algorithm": "CGA",
        "name": "Classical Genetic Algorithm",
        "type": "Classical Evolutionary (GA)",
        "isQuantumInspired": False,
        "metrics": res_cga["metrics"],
        "history": res_cga.get("history", []),
        "runtimeMs": t_cga
    })

    t0 = time.perf_counter()
    res_qubo = run_qubo(net_snapshot, trips, max_steps=req.max_steps, seed=req.seed)
    t_qubo = round((time.perf_counter() - t0) * 1000, 2)
    if not res_qubo or res_qubo.get("status") != "success":
        raise HTTPException(status_code=422, detail="QUBO benchmark failed on disconnected trips.")
    results.append({
        "algorithm": "QUBO",
        "name": "Simulated Quantum Annealing (QUBO)",
        "type": "Classical Transverse-Field Annealing",
        "isQuantumInspired": True,
        "metrics": res_qubo["metrics"],
        "history": res_qubo.get("history", []),
        "runtimeMs": t_qubo
    })

    t0 = time.perf_counter()
    res_qga = run_qga(net_snapshot, trips, pop_size=req.pop_size, max_generations=req.max_steps, seed=req.seed)
    t_qga = round((time.perf_counter() - t0) * 1000, 2)
    if not res_qga or res_qga.get("status") != "success":
        raise HTTPException(status_code=422, detail="QGA benchmark failed on disconnected trips.")
    results.append({
        "algorithm": "QGA",
        "name": "Quantum-Inspired GA (QGA)",
        "type": "Q-bit Rotation Gate Heuristic",
        "isQuantumInspired": True,
        "metrics": res_qga["metrics"],
        "history": res_qga.get("history", []),
        "runtimeMs": t_qga
    })

    base_tstt = res_dijkstra["metrics"]["tstt"] or 1.0
    for r in results:
        tstt = r["metrics"]["tstt"]
        delta_pct = round(((tstt - base_tstt) / base_tstt) * 100, 1)
        r["tsttDeltaPct"] = "Baseline" if r["algorithm"] == "DIJKSTRA" else f"{delta_pct:+.1f}%"

    return {
        "network": net_snapshot.name,
        "fleet_vehicles": num_vehicles,
        "timestamp": time.time(),
        "results": results
    }


@app.post("/incidents/toggle")
def toggle_incident(req: IncidentToggleRequest):
    """
    Injects or clears capacity bottleneck incident on a validated network link.
    """
    lid = req.link_id.strip()
    with _state_lock:
        if not active_network.has_link(lid):
            raise HTTPException(status_code=404, detail=f"Link '{lid}' not found in {active_network.name}.")

        if lid in active_network.incidents:
            active_network.incidents.pop(lid, None)
            traffic_simulator.clear_incident(lid)
            status = "cleared"
        else:
            active_network.incidents[lid] = req.capacity_multiplier
            traffic_simulator.set_incident(lid, req.capacity_multiplier)
            status = "injected"

        active_network.clear_cache()

        return {
            "link_id": lid,
            "status": status,
            "active_incidents": dict(active_network.incidents)
        }


@app.post("/ml/predict")
def predict_features(req: FeaturePredictionRequest):
    """
    Deterministic peak-hour and weather travel-time estimator (not a trained ML model).
    """
    return predict_travel_time(req.model_dump())
