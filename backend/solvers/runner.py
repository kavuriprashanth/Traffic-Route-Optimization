"""Scenario generators and unified benchmark runner for Meridian Phase 2+."""

from __future__ import annotations

from typing import Any

from graph.models import RoadNetwork
from solvers.frank_wolfe import AssignmentResult, run_frank_wolfe, trips_to_od_demand
from solvers.metaheuristics import (
    build_candidate_pool,
    run_astar_fleet,
    run_classical_ga,
    run_dijkstra_fleet,
    run_qiga,
    run_qubo_annealing,
)
from solvers.types import (
    DEFAULT_OVERLOAD_WEIGHT,
    NetworkState,
    SolverResult,
    TripRequest,
    gap_percentage,
)


def make_sioux_falls_fleet_scenario(
    network: RoadNetwork,
    *,
    num_vehicles: int = 40,
    demand_per_vehicle: float = 1500.0,
    seed: int = 42,
) -> list[TripRequest]:
    """Build a deterministic congested fleet scenario on Sioux Falls TNTP OD pairs.

    Selects the highest-demand OD pairs from the official TNTP trips table so
    every vehicle carries realistic corridor volume relative to TNTP link capacities
    (4,800-25,900 veh/h) and BPR congestion genuinely separates solvers.
    """
    import random

    if not network.od_demand:
        raise ValueError("Sioux Falls network has no OD demand loaded.")

    rng = random.Random(seed)
    top_ods = [
        (orig, dest)
        for (orig, dest), flow in sorted(
            network.od_demand.items(),
            key=lambda item: (-item[1], item[0][0], item[0][1]),
        )
        if orig != dest and flow > 0
    ][:20]

    trips: list[TripRequest] = []
    for idx in range(num_vehicles):
        orig, dest = top_ods[idx % len(top_ods)] if idx < len(top_ods) else rng.choice(top_ods)
        trips.append(
            TripRequest(
                trip_id=f"sf_veh_{idx + 1}",
                origin=orig,
                destination=dest,
                demand=float(demand_per_vehicle),
            )
        )
    return trips


def make_hyderabad_hub_scenario(
    network: RoadNetwork,
    *,
    num_vehicles: int = 24,
    demand_per_vehicle: float = 350.0,
) -> list[TripRequest]:
    """Build a deterministic cross-corridor scenario across Hyderabad's snapped hubs."""
    hub_map = {hub.id: hub.node_id for hub in network.hubs}
    pairs = [
        ("gachibowli", "secunderabad"),
        ("nanakramguda", "charminar"),
        ("miyapur", "tank_bund"),
        ("hitec_city", "paradise"),
        ("kukatpally", "mehdipatnam"),
        ("jubilee_hills", "secunderabad"),
        ("banjara_hills", "bowenpally"),
        ("balanagar", "charminar"),
    ]
    valid_pairs = [
        (hub_map[o], hub_map[d]) for o, d in pairs if o in hub_map and d in hub_map
    ]
    trips: list[TripRequest] = []
    for idx in range(num_vehicles):
        orig, dest = valid_pairs[idx % len(valid_pairs)]
        trips.append(
            TripRequest(
                trip_id=f"hyd_veh_{idx + 1}",
                origin=orig,
                destination=dest,
                demand=float(demand_per_vehicle),
            )
        )
    return trips


def compare_solvers(
    network: RoadNetwork,
    trips: list[TripRequest],
    *,
    solvers: tuple[str, ...] = ("DIJKSTRA", "ASTAR", "CGA", "QIGA", "QUBO"),
    k: int = 4,
    seed: int = 42,
    pop_size: int = 24,
    max_generations: int = 40,
    qubo_steps: int = 600,
    qubo_reads: int = 3,
    overload_weight: float = DEFAULT_OVERLOAD_WEIGHT,
    state: NetworkState | None = None,
    print_qubo_size: bool = False,
) -> dict[str, Any]:
    """Run Frank-Wolfe UE/SO reference bounds plus the selected solvers on one scenario."""
    active_state = state or NetworkState()
    od_demand = trips_to_od_demand(trips)

    fw_so: AssignmentResult = run_frank_wolfe(
        network, od_demand, mode="system_optimum", state=active_state
    )
    fw_ue: AssignmentResult = run_frank_wolfe(
        network, od_demand, mode="user_equilibrium", state=active_state
    )
    bound_tstt = fw_so.lower_bound_tstt

    need_pool = any(s in {"CGA", "QIGA", "QUBO"} for s in solvers)
    pool = (
        build_candidate_pool(network, trips, k=k, state=active_state)
        if need_pool
        else None
    )

    results: dict[str, SolverResult] = {}
    for name in solvers:
        key = name.upper()
        if key == "DIJKSTRA":
            results[key] = run_dijkstra_fleet(
                network,
                trips,
                state=active_state,
                bound_tstt=bound_tstt,
                overload_weight=overload_weight,
            )
        elif key == "ASTAR":
            results[key] = run_astar_fleet(
                network,
                trips,
                state=active_state,
                bound_tstt=bound_tstt,
                overload_weight=overload_weight,
            )
        elif key == "CGA":
            results[key] = run_classical_ga(
                network,
                trips,
                k=k,
                pop_size=pop_size,
                max_generations=max_generations,
                overload_weight=overload_weight,
                seed=seed,
                state=active_state,
                candidate_pool=pool,
                bound_tstt=bound_tstt,
            )
        elif key == "QIGA":
            results[key] = run_qiga(
                network,
                trips,
                k=k,
                pop_size=pop_size,
                max_generations=max_generations,
                overload_weight=overload_weight,
                seed=seed,
                state=active_state,
                candidate_pool=pool,
                bound_tstt=bound_tstt,
            )
        elif key == "QUBO":
            res = run_qubo_annealing(
                network,
                trips,
                k=k,
                num_steps=qubo_steps,
                num_reads=qubo_reads,
                overload_weight=overload_weight,
                seed=seed,
                state=active_state,
                candidate_pool=pool,
                bound_tstt=bound_tstt,
            )
            results[key] = res
            if print_qubo_size:
                qsize = res.metadata["qubo_size"]
                print(f"QUBO size ({network.id}, {len(trips)} trips, k={k}): {qsize}")
        else:
            raise ValueError(f"Unsupported solver {name!r}.")

    return {
        "network": network.id,
        "coordinate_system": network.coordinate_system,
        "trip_count": len(trips),
        "total_demand": sum(t.demand for t in trips),
        "seed": seed,
        "k": k,
        "reference_bound": {
            "method": "frank_wolfe_system_optimum",
            "so_lower_bound_tstt": round(bound_tstt, 4),
            "so_tstt": round(fw_so.tstt, 4),
            "so_gap_pct": round(gap_percentage(fw_so.tstt, bound_tstt), 4),
            "so_relative_gap": fw_so.relative_gap,
            "so_iterations": fw_so.iterations,
            "so_runtime_ms": fw_so.runtime_ms,
            "ue_tstt": round(fw_ue.tstt, 4),
            "ue_gap_pct": round(gap_percentage(fw_ue.tstt, bound_tstt), 4),
            "ue_relative_gap": fw_ue.relative_gap,
            "ue_iterations": fw_ue.iterations,
            "ue_runtime_ms": fw_ue.runtime_ms,
        },
        "results": results,
    }
