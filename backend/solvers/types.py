"""Shared data structures and BPR assignment evaluation for Meridian solvers."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from graph.bpr import bpr_travel_time, effective_capacity
from graph.models import LinkData, RoadNetwork

# Documented illustrative passenger-car CO2 emission factor (kg CO2 per veh-km).
CO2_KG_PER_VEH_KM = 0.12
DEFAULT_OVERLOAD_WEIGHT = 5.0


@dataclass(slots=True)
class NetworkState:
    """Dynamic simulation overrides applied uniformly across all solvers."""

    weather_factor: float = 1.0
    incidents: dict[str, float] = field(default_factory=dict)  # link_id -> capacity multiplier

    def incident_multiplier(self, link_id: str) -> float:
        return float(self.incidents.get(link_id, 1.0))

    def is_blocked(self, link_id: str) -> bool:
        return link_id in self.incidents and float(self.incidents[link_id]) <= 0.0


@dataclass(slots=True)
class TripRequest:
    """Single origin-destination vehicle or aggregated flow demand unit."""

    trip_id: str
    origin: str
    destination: str
    demand: float = 1.0


@dataclass(slots=True)
class PathResult:
    """Result of a single-pair shortest-path query."""

    status: str  # "success" | "no_path_found" | "invalid_node" | "empty_graph" | "invalid_weight"
    origin: str
    destination: str
    nodes: list[str]
    link_ids: list[str]
    cost: float
    free_flow_time_min: float
    distance_km: float
    heuristic_used: str = "none"
    expanded_nodes: int = 0


@dataclass(slots=True)
class FleetMetrics:
    """Fleet-level metrics computed strictly from per-link BPR evaluation."""

    tstt: float
    avg_travel_time: float
    total_distance_km: float
    max_vc: float
    mean_vc: float
    severe_bottlenecks: int
    delay_mins: float
    co2_kg: float
    valid_route_pct: float
    overload_penalty: float
    objective: float


@dataclass(slots=True)
class SolverResult:
    """Uniform output envelope for every Meridian solver."""

    algorithm: str
    label: str
    execution_mode: str  # "classical_cpu"
    runtime_ms: float
    routes: list[dict[str, Any]]
    link_volumes: dict[str, float]
    metrics: FleetMetrics
    gap_to_bound_pct: float | None = None
    convergence_history: list[dict[str, float]] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)


def link_free_flow_cost(link: LinkData, state: NetworkState) -> float:
    """Base traversal time (min) under current weather factor; skips closed links separately."""
    weather = max(float(state.weather_factor), 0.25)
    # Free-flow speed drops gently in adverse weather (sqrt scaling keeps realistic bounds).
    return float(link.free_flow_time_min) / (weather**0.5)


def compute_overload_penalty(
    network: RoadNetwork,
    link_volumes: dict[str, float],
    state: NetworkState,
    *,
    overload_weight: float = DEFAULT_OVERLOAD_WEIGHT,
) -> float:
    """Quadratic overload penalty above capacity (V/C > 1.0) scaled by link free-flow time."""
    if overload_weight <= 0.0:
        return 0.0
    penalty = 0.0
    for link_id, vol in link_volumes.items():
        if vol <= 0.0:
            continue
        link = network.link_map[link_id]
        cap = effective_capacity(
            link,
            weather_factor=state.weather_factor,
            incident_multiplier=state.incident_multiplier(link_id),
        )
        excess = (vol / cap) - 1.0
        if excess > 0.0:
            penalty += overload_weight * link.free_flow_time_min * cap * (excess * excess)
    return penalty


def evaluate_assignment(
    network: RoadNetwork,
    trips: list[TripRequest],
    chosen_paths: list[PathResult | None],
    state: NetworkState | None = None,
    *,
    overload_weight: float = DEFAULT_OVERLOAD_WEIGHT,
) -> tuple[dict[str, float], FleetMetrics, list[dict[str, Any]]]:
    """Compute exact link volumes, per-link BPR travel times, and fleet metrics."""
    active_state = state or NetworkState()
    link_volumes: dict[str, float] = {}
    valid_trips = 0
    total_demand = 0.0
    total_distance_km = 0.0
    total_free_flow = 0.0

    for trip, path in zip(trips, chosen_paths):
        total_demand += trip.demand
        if path is None or path.status != "success":
            continue
        valid_trips += 1
        total_distance_km += path.distance_km * trip.demand
        total_free_flow += path.free_flow_time_min * trip.demand
        for lid in path.link_ids:
            link_volumes[lid] = link_volumes.get(lid, 0.0) + trip.demand

    link_times: dict[str, float] = {}
    link_vcs: list[float] = []
    tstt = 0.0
    severe_bottlenecks = 0
    max_vc = 0.0

    for lid, vol in link_volumes.items():
        link = network.link_map[lid]
        inc = active_state.incident_multiplier(lid)
        cap = effective_capacity(
            link,
            weather_factor=active_state.weather_factor,
            incident_multiplier=inc,
        )
        tt = bpr_travel_time(
            link,
            vol,
            weather_factor=active_state.weather_factor,
            incident_multiplier=inc,
        )
        vc = vol / cap
        link_times[lid] = tt
        link_vcs.append(vc)
        tstt += vol * tt
        if vc > max_vc:
            max_vc = vc
        if vc >= 1.0:
            severe_bottlenecks += 1

    routes_out: list[dict[str, Any]] = []
    for trip, path in zip(trips, chosen_paths):
        if path is None or path.status != "success":
            routes_out.append(
                {
                    "trip_id": trip.trip_id,
                    "origin": trip.origin,
                    "destination": trip.destination,
                    "demand": trip.demand,
                    "status": path.status if path else "no_path_found",
                    "nodes": [],
                    "link_ids": [],
                    "travel_time_min": None,
                    "distance_km": 0.0,
                }
            )
            continue
        route_tt = sum(link_times[lid] for lid in path.link_ids)
        routes_out.append(
            {
                "trip_id": trip.trip_id,
                "origin": trip.origin,
                "destination": trip.destination,
                "demand": trip.demand,
                "status": "success",
                "nodes": list(path.nodes),
                "link_ids": list(path.link_ids),
                "travel_time_min": round(route_tt, 4),
                "distance_km": round(path.distance_km, 4),
            }
        )

    overload_penalty = compute_overload_penalty(
        network,
        link_volumes,
        active_state,
        overload_weight=overload_weight,
    )
    avg_tt = (tstt / total_demand) if total_demand > 0 else 0.0
    delay_mins = max(0.0, tstt - total_free_flow)
    valid_pct = (valid_trips / len(trips) * 100.0) if trips else 100.0
    mean_vc = (sum(link_vcs) / len(link_vcs)) if link_vcs else 0.0
    co2_kg = total_distance_km * CO2_KG_PER_VEH_KM

    metrics = FleetMetrics(
        tstt=tstt,
        avg_travel_time=avg_tt,
        total_distance_km=total_distance_km,
        max_vc=max_vc,
        mean_vc=mean_vc,
        severe_bottlenecks=severe_bottlenecks,
        delay_mins=delay_mins,
        co2_kg=co2_kg,
        valid_route_pct=valid_pct,
        overload_penalty=overload_penalty,
        objective=tstt + overload_penalty,
    )
    return link_volumes, metrics, routes_out


def gap_percentage(tstt: float, bound_tstt: float) -> float:
    """Relative optimality gap vs reference lower bound in percent."""
    if bound_tstt <= 0.0:
        return 0.0
    return ((tstt - bound_tstt) / bound_tstt) * 100.0
