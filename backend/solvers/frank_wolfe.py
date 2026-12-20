"""Frank-Wolfe User Equilibrium (UE) and System Optimum (SO) traffic assignment.

Provides the convex reference lower bound against which Meridian benchmarks
all discrete route solvers (Dijkstra, A*, Classical GA, QIGA, QUBO).

Objectives (using each link's own BPR parameters ``b`` and ``power``):
- ``user_equilibrium`` (Wardrop 1st principle):
    minimize sum_e integral_0^{v_e} t_e(w) dw
    link cost = t_e(v_e) = t0_e * (1 + b_e * (v_e / C_e) ** power_e)
- ``system_optimum`` (Wardrop 2nd principle):
    minimize TSTT(v) = sum_e v_e * t_e(v_e)
    marginal cost = mc_e(v_e) = t0_e * (1 + b_e * (power_e + 1) * (v_e / C_e) ** power_e)

Valid lower bound certificate for SO (by convexity of TSTT):
    LB^k = TSTT(v^k) + sum_e mc_e(v^k) * (y_e^k - v_e^k) <= TSTT*
where ``y^k`` is the all-or-nothing flow on current marginal costs.
"""

from __future__ import annotations

import heapq
import math
import time
from dataclasses import dataclass, field
from typing import Literal

from graph.bpr import bpr_integral, bpr_travel_time, effective_capacity
from graph.models import LinkData, RoadNetwork
from solvers.types import NetworkState, TripRequest

AssignmentMode = Literal["user_equilibrium", "system_optimum"]

_PHI_INV = (math.sqrt(5.0) - 1.0) / 2.0  # ~0.6180339887


@dataclass(slots=True)
class AssignmentResult:
    """Output of a Frank-Wolfe traffic assignment run."""

    mode: AssignmentMode
    runtime_ms: float
    iterations: int
    converged: bool
    relative_gap: float
    tstt: float
    beckmann_objective: float
    lower_bound_tstt: float
    link_volumes: dict[str, float]
    max_vc: float
    severe_bottlenecks: int
    total_demand: float
    history: list[dict[str, float]] = field(default_factory=list)


def _marginal_social_cost(
    link: LinkData,
    volume: float,
    state: NetworkState,
) -> float:
    """Derivative d/dv [v * t(v)] using the link's own BPR ``b`` and ``power``."""
    cap = effective_capacity(
        link,
        weather_factor=state.weather_factor,
        incident_multiplier=state.incident_multiplier(link.id),
    )
    power = float(link.bpr_power)
    b = float(link.bpr_b)
    return float(link.free_flow_time_min) * (
        1.0 + b * (power + 1.0) * math.pow(volume / cap, power)
    )


def _all_or_nothing(
    network: RoadNetwork,
    demand_by_origin: dict[str, list[tuple[str, float]]],
    link_costs: dict[str, float],
    state: NetworkState,
) -> dict[str, float]:
    """Assign all OD demand onto minimum-cost paths (one Dijkstra run per origin)."""
    flows: dict[str, float] = {}

    for origin, targets in demand_by_origin.items():
        if origin not in network.nodes:
            continue
        dist: dict[str, float] = {origin: 0.0}
        prev_node: dict[str, str] = {}
        prev_link: dict[str, str] = {}
        heap: list[tuple[float, str]] = [(0.0, origin)]
        visited: set[str] = set()

        while heap:
            g_curr, u = heapq.heappop(heap)
            if u in visited:
                continue
            visited.add(u)
            for link in network.adj.get(u, ()):
                if state.is_blocked(link.id):
                    continue
                v = link.to_node
                if v in visited:
                    continue
                w = link_costs[link.id]
                cand = g_curr + w
                if cand < dist.get(v, math.inf) - 1e-12:
                    dist[v] = cand
                    prev_node[v] = u
                    prev_link[v] = link.id
                    heapq.heappush(heap, (cand, v))

        for dest, demand in targets:
            if dest == origin or dest not in dist:
                continue
            curr = dest
            while curr != origin:
                lid = prev_link[curr]
                flows[lid] = flows.get(lid, 0.0) + demand
                curr = prev_node[curr]

    return flows


def _tstt_of(
    network: RoadNetwork,
    volumes: dict[str, float],
    state: NetworkState,
) -> float:
    total = 0.0
    for lid, vol in volumes.items():
        if vol <= 0.0:
            continue
        lnk = network.link_map[lid]
        tt = bpr_travel_time(
            lnk,
            vol,
            weather_factor=state.weather_factor,
            incident_multiplier=state.incident_multiplier(lid),
        )
        total += vol * tt
    return total


def _beckmann_of(
    network: RoadNetwork,
    volumes: dict[str, float],
    state: NetworkState,
) -> float:
    total = 0.0
    for lid, vol in volumes.items():
        if vol <= 0.0:
            continue
        lnk = network.link_map[lid]
        total += bpr_integral(
            lnk,
            vol,
            weather_factor=state.weather_factor,
            incident_multiplier=state.incident_multiplier(lid),
        )
    return total


def _golden_section_alpha(
    obj_fn,
    *,
    iters: int = 32,
) -> float:
    """Minimize convex scalar function ``obj_fn(alpha)`` over ``alpha in [0, 1]``."""
    lo, hi = 0.0, 1.0
    c = hi - _PHI_INV * (hi - lo)
    d = lo + _PHI_INV * (hi - lo)
    fc = obj_fn(c)
    fd = obj_fn(d)
    for _ in range(iters):
        if fc <= fd:
            hi, d, fd = d, c, fc
            c = hi - _PHI_INV * (hi - lo)
            fc = obj_fn(c)
        else:
            lo, c, fc = c, d, fd
            d = lo + _PHI_INV * (hi - lo)
            fd = obj_fn(d)
    mid = 0.5 * (lo + hi)
    best_alpha, best_val = 0.0, obj_fn(0.0)
    for cand in (mid, 1.0):
        val = obj_fn(cand)
        if val < best_val:
            best_alpha, best_val = cand, val
    return best_alpha


def _group_demand_by_origin(
    od_demand: dict[tuple[str, str], float],
) -> tuple[dict[str, list[tuple[str, float]]], float]:
    grouped: dict[str, list[tuple[str, float]]] = {}
    total = 0.0
    for (orig, dest), flow in od_demand.items():
        if flow <= 0.0 or orig == dest:
            continue
        grouped.setdefault(orig, []).append((dest, float(flow)))
        total += float(flow)
    return grouped, total


def trips_to_od_demand(trips: list[TripRequest]) -> dict[tuple[str, str], float]:
    """Aggregate individual trip requests into an OD demand dictionary."""
    od: dict[tuple[str, str], float] = {}
    for trip in trips:
        key = (trip.origin, trip.destination)
        od[key] = od.get(key, 0.0) + float(trip.demand)
    return od


def run_frank_wolfe(
    network: RoadNetwork,
    od_demand: dict[tuple[str, str], float],
    *,
    mode: AssignmentMode = "system_optimum",
    state: NetworkState | None = None,
    max_iterations: int = 200,
    target_rel_gap: float = 1e-4,
) -> AssignmentResult:
    """Solve User Equilibrium (UE) or System Optimum (SO) via Frank-Wolfe."""
    t_start = time.perf_counter()
    active_state = state or NetworkState()
    demand_by_origin, total_demand = _group_demand_by_origin(od_demand)

    if total_demand <= 0.0 or not network.links:
        return AssignmentResult(
            mode=mode,
            runtime_ms=round((time.perf_counter() - t_start) * 1000.0, 3),
            iterations=0,
            converged=True,
            relative_gap=0.0,
            tstt=0.0,
            beckmann_objective=0.0,
            lower_bound_tstt=0.0,
            link_volumes={},
            max_vc=0.0,
            severe_bottlenecks=0,
            total_demand=0.0,
            history=[],
        )

    # Free-flow initialization (also provides a trivial lower bound on TSTT).
    ff_costs = {lnk.id: float(lnk.free_flow_time_min) for lnk in network.links}
    volumes = _all_or_nothing(network, demand_by_origin, ff_costs, active_state)
    best_lb = sum(vol * ff_costs[lid] for lid, vol in volumes.items())

    history: list[dict[str, float]] = []
    rel_gap = math.inf
    converged = False
    iters_done = 0

    for iteration in range(1, max_iterations + 1):
        iters_done = iteration
        if mode == "user_equilibrium":
            link_costs = {
                lnk.id: bpr_travel_time(
                    lnk,
                    volumes.get(lnk.id, 0.0),
                    weather_factor=active_state.weather_factor,
                    incident_multiplier=active_state.incident_multiplier(lnk.id),
                )
                for lnk in network.links
            }
        else:
            link_costs = {
                lnk.id: _marginal_social_cost(lnk, volumes.get(lnk.id, 0.0), active_state)
                for lnk in network.links
            }

        aux_flows = _all_or_nothing(network, demand_by_origin, link_costs, active_state)

        curr_tstt = _tstt_of(network, volumes, active_state)
        curr_beckmann = _beckmann_of(network, volumes, active_state)

        all_keys = set(volumes) | set(aux_flows)
        curr_cost_sum = sum(volumes.get(k, 0.0) * link_costs[k] for k in volumes)
        aux_cost_sum = sum(aux_flows.get(k, 0.0) * link_costs[k] for k in aux_flows)
        gap_num = max(0.0, curr_cost_sum - aux_cost_sum)
        rel_gap = (gap_num / curr_cost_sum) if curr_cost_sum > 0.0 else 0.0

        if mode == "system_optimum":
            lb_iter = curr_tstt + (aux_cost_sum - curr_cost_sum)
            if lb_iter > best_lb:
                best_lb = lb_iter

        history.append(
            {
                "iteration": float(iteration),
                "tstt": round(curr_tstt, 4),
                "beckmann": round(curr_beckmann, 4),
                "relative_gap": rel_gap,
                "lower_bound": round(best_lb, 4),
            }
        )

        if rel_gap <= target_rel_gap:
            converged = True
            break

        # Build scalar objective along segment (1 - alpha) * v + alpha * y.
        active_links = [
            (
                network.link_map[lid],
                volumes.get(lid, 0.0),
                aux_flows.get(lid, 0.0),
                active_state.incident_multiplier(lid),
            )
            for lid in all_keys
        ]

        if mode == "user_equilibrium":
            def line_obj(alpha: float) -> float:
                total = 0.0
                one_minus = 1.0 - alpha
                for lnk, v_curr, y_aux, inc in active_links:
                    w = one_minus * v_curr + alpha * y_aux
                    if w > 0.0:
                        total += bpr_integral(
                            lnk,
                            w,
                            weather_factor=active_state.weather_factor,
                            incident_multiplier=inc,
                        )
                return total
        else:
            def line_obj(alpha: float) -> float:
                total = 0.0
                one_minus = 1.0 - alpha
                for lnk, v_curr, y_aux, inc in active_links:
                    w = one_minus * v_curr + alpha * y_aux
                    if w > 0.0:
                        tt = bpr_travel_time(
                            lnk,
                            w,
                            weather_factor=active_state.weather_factor,
                            incident_multiplier=inc,
                        )
                        total += w * tt
                return total

        alpha_star = _golden_section_alpha(line_obj)
        one_minus = 1.0 - alpha_star
        new_volumes: dict[str, float] = {}
        for lid in all_keys:
            updated = one_minus * volumes.get(lid, 0.0) + alpha_star * aux_flows.get(lid, 0.0)
            if updated > 1e-10:
                new_volumes[lid] = updated
        volumes = new_volumes

    final_tstt = _tstt_of(network, volumes, active_state)
    final_beckmann = _beckmann_of(network, volumes, active_state)

    # Ensure lower bound never exceeds final primal objective due to float noise.
    if mode == "system_optimum":
        best_lb = min(best_lb, final_tstt)

    max_vc = 0.0
    severe_bottlenecks = 0
    for lid, vol in volumes.items():
        cap = effective_capacity(
            network.link_map[lid],
            weather_factor=active_state.weather_factor,
            incident_multiplier=active_state.incident_multiplier(lid),
        )
        vc = vol / cap
        if vc > max_vc:
            max_vc = vc
        if vc >= 1.0:
            severe_bottlenecks += 1

    runtime_ms = round((time.perf_counter() - t_start) * 1000.0, 3)
    return AssignmentResult(
        mode=mode,
        runtime_ms=runtime_ms,
        iterations=iters_done,
        converged=converged,
        relative_gap=rel_gap,
        tstt=final_tstt,
        beckmann_objective=final_beckmann,
        lower_bound_tstt=best_lb,
        link_volumes=volumes,
        max_vc=max_vc,
        severe_bottlenecks=severe_bottlenecks,
        total_demand=total_demand,
        history=history,
    )
