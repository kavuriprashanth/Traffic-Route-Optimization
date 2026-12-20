"""Reproducible multi-repeat benchmark service with 95% Student-t CIs."""

from __future__ import annotations

import math
from typing import Any

from app.schemas import BenchmarkRequest
from app.services.traffic_state import TrafficStateManager
from graph.loader import load_network
from solvers import (
    compare_solvers,
    make_hyderabad_hub_scenario,
    make_sioux_falls_fleet_scenario,
)

# Two-sided 95% Student-t critical values for degrees of freedom 1..9.
_T_95_TABLE: dict[int, float] = {
    1: 12.7062,
    2: 4.3027,
    3: 3.1824,
    4: 2.7764,
    5: 2.5706,
    6: 2.4469,
    7: 2.3646,
    8: 2.3060,
    9: 2.2622,
}


def _mean_and_ci95(values: list[float]) -> tuple[float, float]:
    n = len(values)
    if n == 0:
        return 0.0, 0.0
    mean = sum(values) / n
    if n == 1:
        return mean, 0.0
    var = sum((x - mean) ** 2 for x in values) / (n - 1)
    std = math.sqrt(var)
    t_crit = _T_95_TABLE.get(n - 1, 1.96)
    return mean, t_crit * std / math.sqrt(n)


def execute_benchmark(
    req: BenchmarkRequest,
    traffic_manager: TrafficStateManager,
) -> dict[str, Any]:
    """Run reproducible single- or multi-repeat benchmark against FW-SO lower bound."""
    net = load_network(req.network_id)
    state = traffic_manager.get_network_state(req.network_id)

    if req.network_id == "sioux_falls":
        trips = make_sioux_falls_fleet_scenario(
            net,
            num_vehicles=req.fleet_size,
            demand_per_vehicle=1500.0 * req.demand_scale,
            seed=req.seed,
        )
    else:
        trips = make_hyderabad_hub_scenario(
            net,
            num_vehicles=req.fleet_size,
            demand_per_vehicle=350.0 * req.demand_scale,
        )

    # Deduplicate requested solvers while preserving caller order.
    solvers_tuple = tuple(dict.fromkeys(req.solvers))

    repeat_runs: list[dict[str, Any]] = []
    per_solver_samples: dict[str, list[dict[str, Any]]] = {s: [] for s in solvers_tuple}
    convergence_by_solver: dict[str, list[dict[str, float]]] = {}
    qubo_size: dict[str, Any] | None = None
    reference_bound: dict[str, Any] | None = None

    for rep in range(req.repeats):
        rep_seed = req.seed + rep
        out = compare_solvers(
            net,
            trips,
            solvers=solvers_tuple,
            k=req.k_paths,
            seed=rep_seed,
            pop_size=req.pop_size,
            max_generations=req.max_generations,
            qubo_steps=req.qubo_steps,
            qubo_reads=req.qubo_reads,
            overload_weight=req.overload_weight,
            state=state,
        )
        if reference_bound is None:
            reference_bound = out["reference_bound"]

        rep_summary: dict[str, Any] = {"repeat": rep + 1, "seed": rep_seed, "solvers": {}}
        for algo, res in out["results"].items():
            sample = {
                "tstt": res.metrics.tstt,
                "objective": res.metrics.objective,
                "gap_to_bound_pct": res.gap_to_bound_pct or 0.0,
                "runtime_ms": res.runtime_ms,
                "max_vc": res.metrics.max_vc,
                "severe_bottlenecks": res.metrics.severe_bottlenecks,
                "delay_mins": res.metrics.delay_mins,
                "co2_kg": res.metrics.co2_kg,
                "valid_route_pct": res.metrics.valid_route_pct,
                "label": res.label,
                "execution_mode": res.execution_mode,
            }
            per_solver_samples[algo].append(sample)
            rep_summary["solvers"][algo] = {
                "tstt": round(res.metrics.tstt, 3),
                "gap_to_bound_pct": round(res.gap_to_bound_pct or 0.0, 3),
                "runtime_ms": res.runtime_ms,
                "max_vc": round(res.metrics.max_vc, 3),
            }
            if rep == 0:
                convergence_by_solver[algo] = res.convergence_history
            if algo == "QUBO" and "qubo_size" in res.metadata:
                qubo_size = res.metadata["qubo_size"]
        repeat_runs.append(rep_summary)

    leaderboard: list[dict[str, Any]] = []
    for algo in solvers_tuple:
        samples = per_solver_samples[algo]
        tstt_mean, tstt_ci = _mean_and_ci95([s["tstt"] for s in samples])
        gap_mean, gap_ci = _mean_and_ci95([s["gap_to_bound_pct"] for s in samples])
        rt_mean, rt_ci = _mean_and_ci95([s["runtime_ms"] for s in samples])
        vc_mean, _ = _mean_and_ci95([s["max_vc"] for s in samples])
        delay_mean, _ = _mean_and_ci95([s["delay_mins"] for s in samples])
        co2_mean, _ = _mean_and_ci95([s["co2_kg"] for s in samples])

        leaderboard.append(
            {
                "algorithm": algo,
                "label": samples[0]["label"],
                "execution_mode": samples[0]["execution_mode"],
                "repeats": len(samples),
                "tstt_mean": round(tstt_mean, 3),
                "tstt_ci95": round(tstt_ci, 3),
                "gap_mean_pct": round(gap_mean, 3),
                "gap_ci95_pct": round(gap_ci, 3),
                "runtime_mean_ms": round(rt_mean, 3),
                "runtime_ci95_ms": round(rt_ci, 3),
                "max_vc_mean": round(vc_mean, 3),
                "delay_mins_mean": round(delay_mean, 3),
                "co2_kg_mean": round(co2_mean, 3),
                "valid_route_pct": round(
                    sum(s["valid_route_pct"] for s in samples) / len(samples), 1
                ),
            }
        )

    leaderboard.sort(key=lambda item: (item["tstt_mean"], item["runtime_mean_ms"]))

    return {
        "network_id": req.network_id,
        "coordinate_system": net.coordinate_system,
        "traffic_mode": "simulated_bpr",
        "execution_mode": "classical_cpu",
        "fleet_size": req.fleet_size,
        "demand_scale": req.demand_scale,
        "total_demand": round(sum(t.demand for t in trips), 2),
        "k_paths": req.k_paths,
        "seed": req.seed,
        "repeats": req.repeats,
        "solvers": list(solvers_tuple),
        "weather_factor": state.weather_factor,
        "active_incident_count": len(state.incidents),
        "reference_bound": reference_bound,
        "qubo_size": qubo_size,
        "leaderboard": leaderboard,
        "convergence": convergence_by_solver,
        "repeat_log": repeat_runs,
    }
