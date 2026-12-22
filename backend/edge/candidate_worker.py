"""Isolated subprocess entry point for the time-bounded candidate solver."""

from __future__ import annotations

import json
import sys

from edge.config import EdgeConfig, RouteConfig
from edge.network import build_network
from graph.models import RoadNetwork
from solvers.metaheuristics import run_classical_ga
from solvers.types import TripRequest


def run(payload: dict[str, object]) -> dict[str, object]:
    route_payload = payload["routes"]
    if not isinstance(route_payload, list) or len(route_payload) != 2:
        raise ValueError("Candidate worker requires exactly two route configurations.")
    config = EdgeConfig(
        routes=(_parse_route(route_payload[0]), _parse_route(route_payload[1])),
        candidate_population_size=int(payload["population_size"]),
        candidate_generations=int(payload["generations"]),
        candidate_seed=int(payload["seed"]),
        overload_weight=float(payload["overload_weight"]),
    )
    network: RoadNetwork = build_network(config)
    demand = float(payload["demand"])
    trip = TripRequest("aggregate-demand", "origin", "destination", demand=demand)
    result = run_classical_ga(
        network,
        [trip],
        k=2,
        pop_size=config.candidate_population_size,
        max_generations=config.candidate_generations,
        seed=config.candidate_seed,
        overload_weight=config.overload_weight,
    )
    if not result.routes or result.routes[0]["status"] != "success":
        raise RuntimeError("Candidate solver did not return a valid route.")
    route_ids = {
        str(network.link_map[link_id].metadata["route_id"])
        for link_id in result.routes[0]["link_ids"]
        if "route_id" in network.link_map[link_id].metadata
    }
    if len(route_ids) != 1:
        raise RuntimeError("Candidate solver route could not be mapped to A or B.")
    return {
        "route": route_ids.pop(),
        "tstt": result.metrics.tstt,
        "runtime_ms": result.runtime_ms,
    }


def _parse_route(payload: object) -> RouteConfig:
    if not isinstance(payload, dict):
        raise ValueError("Route configuration must be an object.")
    return RouteConfig(
        route_id=str(payload["route_id"]),
        length_km=float(payload["length_km"]),
        free_flow_time_min=float(payload["free_flow_time_min"]),
        capacity_vehicles_per_hour=float(payload["capacity_vehicles_per_hour"]),
        bpr_b=float(payload["bpr_b"]),
        bpr_power=float(payload["bpr_power"]),
    )


def main() -> None:
    payload = json.load(sys.stdin)
    json.dump(run(payload), sys.stdout)


if __name__ == "__main__":
    main()
