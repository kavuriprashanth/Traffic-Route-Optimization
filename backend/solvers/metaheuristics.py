"""Fleet-level routing solvers: Dijkstra, A*, Classical GA, QIGA, and QUBO SA.

All algorithms run classically on CPU (``execution_mode = "classical_cpu"``) and
share one graph, one BPR evaluator (per-link ``b`` and ``power``), and Yen's
k-shortest loop-free candidate generator.

Key algorithmic differences between Classical GA and QIGA:
- Classical GA stores explicit discrete integer chromosomes (one candidate index
  per trip) and evolves them with tournament selection, uniform crossover, and
  random gene mutation with elitism.
- QIGA (Quantum-Inspired Genetic Algorithm, classical CPU) stores a register of
  q-bit angle parameters ``theta[i][j]`` encoding amplitudes ``(cos(theta), sin(theta))``
  whose normalized ``sin^2(theta)`` values form a categorical probability distribution
  over each trip's k candidate routes. Each generation observes discrete routes
  by sampling from those probabilities, preserves the global best via elitism,
  and applies rotation-gate updates ``theta += delta_theta * sign`` toward the
  global best assignment.
"""

from __future__ import annotations

import math
import random
import time
from typing import Any

from graph.bpr import effective_capacity
from graph.models import RoadNetwork
from solvers.shortest_path import (
    astar_shortest_path,
    dijkstra_shortest_path,
    yen_k_shortest_paths,
)
from solvers.types import (
    DEFAULT_OVERLOAD_WEIGHT,
    NetworkState,
    PathResult,
    SolverResult,
    TripRequest,
    evaluate_assignment,
    gap_percentage,
)


def build_candidate_pool(
    network: RoadNetwork,
    trips: list[TripRequest],
    *,
    k: int = 4,
    state: NetworkState | None = None,
) -> list[list[PathResult]]:
    """Compute up to ``k`` loop-free Yen candidate paths per trip (cached by OD pair)."""
    active_state = state or NetworkState()
    cache: dict[tuple[str, str], list[PathResult]] = {}
    pool: list[list[PathResult]] = []

    for trip in trips:
        key = (trip.origin, trip.destination)
        if key not in cache:
            cache[key] = yen_k_shortest_paths(
                network,
                trip.origin,
                trip.destination,
                k=k,
                state=active_state,
            )
        pool.append(cache[key])
    return pool


class _FastEvaluator:
    """Pre-indexed BPR TSTT + overload evaluator for fast metaheuristic inner loops."""

    def __init__(
        self,
        network: RoadNetwork,
        trips: list[TripRequest],
        pool: list[list[PathResult]],
        state: NetworkState,
        overload_weight: float,
    ) -> None:
        self.demands = [float(t.demand) for t in trips]
        self.overload_weight = float(overload_weight)

        link_to_idx: dict[str, int] = {}
        self.t0: list[float] = []
        self.cap: list[float] = []
        self.bpr_b: list[float] = []
        self.bpr_power: list[float] = []

        self.cand_link_idxs: list[list[list[int]]] = []
        for paths in pool:
            trip_cands: list[list[int]] = []
            for path in paths:
                idxs: list[int] = []
                for lid in path.link_ids:
                    idx = link_to_idx.get(lid)
                    if idx is None:
                        idx = len(link_to_idx)
                        link_to_idx[lid] = idx
                        lnk = network.link_map[lid]
                        self.t0.append(float(lnk.free_flow_time_min))
                        self.cap.append(
                            effective_capacity(
                                lnk,
                                weather_factor=state.weather_factor,
                                incident_multiplier=state.incident_multiplier(lid),
                            )
                        )
                        self.bpr_b.append(float(lnk.bpr_b))
                        self.bpr_power.append(float(lnk.bpr_power))
                    idxs.append(idx)
                trip_cands.append(idxs)
            self.cand_link_idxs.append(trip_cands)

        self.num_links = len(link_to_idx)

    def score(self, assignment: list[int]) -> tuple[float, float]:
        """Return ``(objective, tstt)`` for a candidate-index chromosome."""
        vols = [0.0] * self.num_links
        for trip_idx, choice in enumerate(assignment):
            cands = self.cand_link_idxs[trip_idx]
            if not cands:
                continue
            d = self.demands[trip_idx]
            for lidx in cands[choice]:
                vols[lidx] += d

        tstt = 0.0
        penalty = 0.0
        ow = self.overload_weight
        for lidx, v in enumerate(vols):
            if v <= 0.0:
                continue
            t0 = self.t0[lidx]
            cap = self.cap[lidx]
            vc = v / cap
            tt = t0 * (1.0 + self.bpr_b[lidx] * math.pow(vc, self.bpr_power[lidx]))
            tstt += v * tt
            if ow > 0.0 and vc > 1.0:
                excess = vc - 1.0
                penalty += ow * t0 * cap * (excess * excess)
        return tstt + penalty, tstt


def _paths_from_assignment(
    pool: list[list[PathResult]],
    assignment: list[int],
) -> list[PathResult | None]:
    chosen: list[PathResult | None] = []
    for cands, choice in zip(pool, assignment):
        if not cands:
            chosen.append(None)
        else:
            chosen.append(cands[choice])
    return chosen


def run_dijkstra_fleet(
    network: RoadNetwork,
    trips: list[TripRequest],
    *,
    state: NetworkState | None = None,
    bound_tstt: float | None = None,
    overload_weight: float = DEFAULT_OVERLOAD_WEIGHT,
) -> SolverResult:
    """All-or-nothing free-flow shortest-path baseline using Dijkstra."""
    t_start = time.perf_counter()
    active_state = state or NetworkState()
    cache: dict[tuple[str, str], PathResult] = {}
    chosen: list[PathResult | None] = []
    total_expanded = 0

    for trip in trips:
        key = (trip.origin, trip.destination)
        if key not in cache:
            cache[key] = dijkstra_shortest_path(
                network, trip.origin, trip.destination, state=active_state
            )
            total_expanded += cache[key].expanded_nodes
        chosen.append(cache[key])

    link_volumes, metrics, routes_out = evaluate_assignment(
        network, trips, chosen, active_state, overload_weight=overload_weight
    )
    runtime_ms = round((time.perf_counter() - t_start) * 1000.0, 3)
    gap = gap_percentage(metrics.tstt, bound_tstt) if bound_tstt is not None else None

    return SolverResult(
        algorithm="DIJKSTRA",
        label="Dijkstra (free-flow AON)",
        execution_mode="classical_cpu",
        runtime_ms=runtime_ms,
        routes=routes_out,
        link_volumes=link_volumes,
        metrics=metrics,
        gap_to_bound_pct=gap,
        convergence_history=[
            {
                "step": 0.0,
                "best_objective": round(metrics.objective, 4),
                "best_tstt": round(metrics.tstt, 4),
            }
        ],
        metadata={"expanded_nodes_unique_od": total_expanded, "unique_od_pairs": len(cache)},
    )


def run_astar_fleet(
    network: RoadNetwork,
    trips: list[TripRequest],
    *,
    state: NetworkState | None = None,
    bound_tstt: float | None = None,
    overload_weight: float = DEFAULT_OVERLOAD_WEIGHT,
) -> SolverResult:
    """All-or-nothing free-flow shortest-path baseline using admissible A*."""
    t_start = time.perf_counter()
    active_state = state or NetworkState()
    cache: dict[tuple[str, str], PathResult] = {}
    chosen: list[PathResult | None] = []
    total_expanded = 0
    heuristics: set[str] = set()

    for trip in trips:
        key = (trip.origin, trip.destination)
        if key not in cache:
            cache[key] = astar_shortest_path(
                network, trip.origin, trip.destination, state=active_state
            )
            total_expanded += cache[key].expanded_nodes
            heuristics.add(cache[key].heuristic_used)
        chosen.append(cache[key])

    link_volumes, metrics, routes_out = evaluate_assignment(
        network, trips, chosen, active_state, overload_weight=overload_weight
    )
    runtime_ms = round((time.perf_counter() - t_start) * 1000.0, 3)
    gap = gap_percentage(metrics.tstt, bound_tstt) if bound_tstt is not None else None

    return SolverResult(
        algorithm="ASTAR",
        label="A* (admissible free-flow AON)",
        execution_mode="classical_cpu",
        runtime_ms=runtime_ms,
        routes=routes_out,
        link_volumes=link_volumes,
        metrics=metrics,
        gap_to_bound_pct=gap,
        convergence_history=[
            {
                "step": 0.0,
                "best_objective": round(metrics.objective, 4),
                "best_tstt": round(metrics.tstt, 4),
            }
        ],
        metadata={
            "expanded_nodes_unique_od": total_expanded,
            "unique_od_pairs": len(cache),
            "heuristics_used": sorted(heuristics),
        },
    )


def run_classical_ga(
    network: RoadNetwork,
    trips: list[TripRequest],
    *,
    k: int = 4,
    pop_size: int = 24,
    max_generations: int = 40,
    mutation_rate: float = 0.08,
    elite_count: int = 2,
    overload_weight: float = DEFAULT_OVERLOAD_WEIGHT,
    seed: int = 42,
    state: NetworkState | None = None,
    candidate_pool: list[list[PathResult]] | None = None,
    bound_tstt: float | None = None,
) -> SolverResult:
    """Classical Genetic Algorithm with shortest-path seeding and elitism."""
    t_start = time.perf_counter()
    active_state = state or NetworkState()
    rng = random.Random(seed)
    pool = candidate_pool if candidate_pool is not None else build_candidate_pool(
        network, trips, k=k, state=active_state
    )
    evaluator = _FastEvaluator(network, trips, pool, active_state, overload_weight)
    num_trips = len(trips)
    k_sizes = [len(cands) for cands in pool]
    pop_size = max(4, int(pop_size))
    elite_count = max(1, min(int(elite_count), pop_size - 1))

    # Individual 0 is seeded with shortest path (index 0) for every trip.
    population: list[list[int]] = [[0] * num_trips]
    for _ in range(1, pop_size):
        chrom = [
            0 if (sz <= 1 or rng.random() < 0.5) else rng.randrange(sz)
            for sz in k_sizes
        ]
        population.append(chrom)

    def _eval_pop(pop: list[list[int]]) -> list[tuple[float, float]]:
        return [evaluator.score(chrom) for chrom in pop]

    scores = _eval_pop(population)
    best_idx = min(range(pop_size), key=lambda i: scores[i][0])
    best_chrom = list(population[best_idx])
    best_obj, best_tstt = scores[best_idx]

    history = [
        {"step": 0.0, "best_objective": round(best_obj, 4), "best_tstt": round(best_tstt, 4)}
    ]

    def _tournament() -> list[int]:
        contestants = rng.sample(range(pop_size), k=min(3, pop_size))
        winner = min(contestants, key=lambda i: scores[i][0])
        return population[winner]

    for gen in range(1, max_generations + 1):
        ranked = sorted(range(pop_size), key=lambda i: scores[i][0])
        next_pop: list[list[int]] = [list(population[i]) for i in ranked[:elite_count]]

        while len(next_pop) < pop_size:
            p1 = _tournament()
            p2 = _tournament()
            child = [
                p1[g] if rng.random() < 0.5 else p2[g]
                for g in range(num_trips)
            ]
            for g, sz in enumerate(k_sizes):
                if sz > 1 and rng.random() < mutation_rate:
                    child[g] = rng.randrange(sz)
            next_pop.append(child)

        population = next_pop
        scores = _eval_pop(population)
        gen_best_idx = min(range(pop_size), key=lambda i: scores[i][0])
        if scores[gen_best_idx][0] < best_obj:
            best_obj, best_tstt = scores[gen_best_idx]
            best_chrom = list(population[gen_best_idx])

        history.append(
            {
                "step": float(gen),
                "best_objective": round(best_obj, 4),
                "best_tstt": round(best_tstt, 4),
            }
        )

    chosen = _paths_from_assignment(pool, best_chrom)
    link_volumes, metrics, routes_out = evaluate_assignment(
        network, trips, chosen, active_state, overload_weight=overload_weight
    )
    runtime_ms = round((time.perf_counter() - t_start) * 1000.0, 3)
    gap = gap_percentage(metrics.tstt, bound_tstt) if bound_tstt is not None else None

    return SolverResult(
        algorithm="CGA",
        label="Classical GA (seeded + elitism)",
        execution_mode="classical_cpu",
        runtime_ms=runtime_ms,
        routes=routes_out,
        link_volumes=link_volumes,
        metrics=metrics,
        gap_to_bound_pct=gap,
        convergence_history=history,
        metadata={
            "seed": seed,
            "k": k,
            "pop_size": pop_size,
            "max_generations": max_generations,
            "mutation_rate": mutation_rate,
            "elite_count": elite_count,
            "seeded_shortest_path": True,
            "overload_weight": overload_weight,
        },
    )


def run_qiga(
    network: RoadNetwork,
    trips: list[TripRequest],
    *,
    k: int = 4,
    pop_size: int = 24,
    max_generations: int = 40,
    theta_step: float = 0.08,
    min_theta: float = 0.12,
    max_theta: float = (math.pi / 2.0) - 0.12,
    overload_weight: float = DEFAULT_OVERLOAD_WEIGHT,
    seed: int = 42,
    state: NetworkState | None = None,
    candidate_pool: list[list[PathResult]] | None = None,
    bound_tstt: float | None = None,
) -> SolverResult:
    """Quantum-Inspired GA (classical CPU) using q-bit angles and rotation gates."""
    t_start = time.perf_counter()
    active_state = state or NetworkState()
    rng = random.Random(seed)
    pool = candidate_pool if candidate_pool is not None else build_candidate_pool(
        network, trips, k=k, state=active_state
    )
    evaluator = _FastEvaluator(network, trips, pool, active_state, overload_weight)
    num_trips = len(trips)
    k_sizes = [len(cands) for cands in pool]
    pop_size = max(4, int(pop_size))

    # Shortest-path seeding: initialize elite reference to candidate 0 for every trip.
    best_chrom = [0] * num_trips
    best_obj, best_tstt = evaluator.score(best_chrom)

    # Q-bit register angles theta[ind][trip][cand]: probability weight is sin^2(theta).
    # Shortest-path candidate (j == 0) starts biased at ~0.60 probability; others share ~0.40.
    def _init_angles() -> list[list[float]]:
        regs: list[list[float]] = []
        for sz in k_sizes:
            if sz <= 1:
                regs.append([math.pi / 2.0] * max(sz, 1))
                continue
            p0 = 0.60
            p_other = 0.40 / (sz - 1)
            row = [math.asin(math.sqrt(p0))] + [math.asin(math.sqrt(p_other))] * (sz - 1)
            regs.append(row)
        return regs

    population_angles: list[list[list[float]]] = [_init_angles() for _ in range(pop_size)]

    def _observe(angles: list[list[float]]) -> list[int]:
        chrom: list[int] = []
        for trip_idx, sz in enumerate(k_sizes):
            if sz <= 1:
                chrom.append(0)
                continue
            weights = [math.sin(th) ** 2 for th in angles[trip_idx]]
            total_w = sum(weights)
            r = rng.random() * total_w
            acc = 0.0
            picked = sz - 1
            for j, w in enumerate(weights):
                acc += w
                if r <= acc:
                    picked = j
                    break
            chrom.append(picked)
        return chrom

    def _rotate_toward_best(angles: list[list[float]], observed: list[int]) -> None:
        for trip_idx, sz in enumerate(k_sizes):
            if sz <= 1:
                continue
            best_j = best_chrom[trip_idx]
            obs_j = observed[trip_idx]
            if obs_j == best_j:
                continue
            # Quantum-inspired rotation gate: nudge theta toward global best bitstring.
            for j in range(sz):
                if j == best_j:
                    updated = angles[trip_idx][j] + theta_step
                elif j == obs_j:
                    updated = angles[trip_idx][j] - theta_step
                else:
                    continue
                angles[trip_idx][j] = min(max(updated, min_theta), max_theta)

    history = [
        {"step": 0.0, "best_objective": round(best_obj, 4), "best_tstt": round(best_tstt, 4)}
    ]

    for gen in range(1, max_generations + 1):
        observed_pop: list[list[int]] = []
        for ind in range(pop_size):
            # Generation 0 already holds the shortest-path seed as the elite reference.
            chrom = _observe(population_angles[ind])
            obj, tstt = evaluator.score(chrom)
            observed_pop.append(chrom)
            if obj < best_obj:
                best_obj, best_tstt = obj, tstt
                best_chrom = list(chrom)

        # Apply rotation-gate updates after the generation's elite is updated.
        for ind in range(pop_size):
            _rotate_toward_best(population_angles[ind], observed_pop[ind])

        history.append(
            {
                "step": float(gen),
                "best_objective": round(best_obj, 4),
                "best_tstt": round(best_tstt, 4),
            }
        )

    chosen = _paths_from_assignment(pool, best_chrom)
    link_volumes, metrics, routes_out = evaluate_assignment(
        network, trips, chosen, active_state, overload_weight=overload_weight
    )
    runtime_ms = round((time.perf_counter() - t_start) * 1000.0, 3)
    gap = gap_percentage(metrics.tstt, bound_tstt) if bound_tstt is not None else None

    return SolverResult(
        algorithm="QIGA",
        label="QIGA (quantum-inspired, classical CPU)",
        execution_mode="classical_cpu",
        runtime_ms=runtime_ms,
        routes=routes_out,
        link_volumes=link_volumes,
        metrics=metrics,
        gap_to_bound_pct=gap,
        convergence_history=history,
        metadata={
            "seed": seed,
            "k": k,
            "pop_size": pop_size,
            "max_generations": max_generations,
            "theta_step": theta_step,
            "seeded_shortest_path": True,
            "encoding": "q-bit angle theta with normalized sin^2(theta) observation",
            "difference_vs_cga": (
                "Maintains probabilistic q-bit angle registers updated via rotation gates "
                "toward the global best assignment instead of integer crossover/mutation."
            ),
            "overload_weight": overload_weight,
        },
    )


def build_qubo_matrix(
    network: RoadNetwork,
    trips: list[TripRequest],
    pool: list[list[PathResult]],
    state: NetworkState,
    *,
    penalty_one_hot: float | None = None,
    penalty_capacity: float = 1.0,
) -> tuple[dict[tuple[int, int], float], list[tuple[int, int]], dict[str, Any]]:
    """Build sparse upper-triangular QUBO ``Q`` for fleet route selection.

    Binary decision variable ``x_{i,j} in {0, 1}`` indicates trip ``i`` takes
    candidate route ``j``.

    Energy (all terms in units of veh * min):
        E(x) = sum_{i,j} d_i * t0(path_{i,j}) * x_{i,j}
             + P_oh * sum_i (sum_j x_{i,j} - 1)^2
             + P_cap * sum_e (b_e * t0_e / C_e) * (sum_{i,j on e} d_i x_{i,j})^2
    Notice that at V/C = 1, the quadratic proxy equals the exact BPR delay term
    ``t0_e * b_e * v_e`` in veh * min.
    """
    var_map: list[tuple[int, int]] = []  # flat_var_idx -> (trip_idx, cand_idx)
    trip_vars: list[list[int]] = []
    q: dict[tuple[int, int], float] = {}

    def _add(u: int, v: int, val: float) -> None:
        if val == 0.0:
            return
        if u > v:
            u, v = v, u
        q[(u, v)] = q.get((u, v), 0.0) + val

    link_users: dict[str, list[tuple[int, int, float]]] = {}
    max_linear_cost = 1.0

    for trip_idx, (trip, cands) in enumerate(zip(trips, pool)):
        vars_for_trip: list[int] = []
        d = float(trip.demand)
        for cand_idx, path in enumerate(cands):
            vid = len(var_map)
            var_map.append((trip_idx, cand_idx))
            vars_for_trip.append(vid)

            linear = d * float(path.free_flow_time_min)
            # Include self-load capacity term on diagonal (since x_{i,j}^2 = x_{i,j}).
            if penalty_capacity > 0.0:
                for lid in path.link_ids:
                    lnk = network.link_map[lid]
                    cap = effective_capacity(
                        lnk,
                        weather_factor=state.weather_factor,
                        incident_multiplier=state.incident_multiplier(lid),
                    )
                    linear += penalty_capacity * (
                        lnk.bpr_b * lnk.free_flow_time_min * (d * d) / cap
                    )
                    link_users.setdefault(lid, []).append((vid, trip_idx, d))
            max_linear_cost = max(max_linear_cost, linear)
            _add(vid, vid, linear)
        trip_vars.append(vars_for_trip)

    # Quadratic shared-link congestion interactions across distinct trips.
    if penalty_capacity > 0.0:
        for lid, users in link_users.items():
            if len(users) < 2:
                continue
            lnk = network.link_map[lid]
            cap = effective_capacity(
                lnk,
                weather_factor=state.weather_factor,
                incident_multiplier=state.incident_multiplier(lid),
            )
            coeff_base = penalty_capacity * 2.0 * (lnk.bpr_b * lnk.free_flow_time_min / cap)
            n_users = len(users)
            for a in range(n_users):
                va, ta, da = users[a]
                for b in range(a + 1, n_users):
                    vb, tb, db = users[b]
                    if ta == tb:
                        continue
                    _add(va, vb, coeff_base * da * db)

    # One-hot constraint penalty per trip: P_oh * (sum_j x_{i,j} - 1)^2.
    p_oh = (
        float(penalty_one_hot)
        if penalty_one_hot is not None
        else max(10.0, max_linear_cost * 3.0)
    )
    for vars_for_trip in trip_vars:
        if not vars_for_trip:
            continue
        for v in vars_for_trip:
            _add(v, v, -p_oh)
        for a in range(len(vars_for_trip)):
            va = vars_for_trip[a]
            for b in range(a + 1, len(vars_for_trip)):
                _add(va, vars_for_trip[b], 2.0 * p_oh)

    # Strip exact zeros.
    q = {key: val for key, val in q.items() if abs(val) > 1e-12}
    n_vars = len(var_map)
    n_linear = sum(1 for u, v in q if u == v)
    n_quad = len(q) - n_linear
    max_pairs = (n_vars * (n_vars - 1)) // 2
    qubo_size = {
        "num_variables": n_vars,
        "num_linear": n_linear,
        "num_quadratic": n_quad,
        "num_nonzero_total": len(q),
        "density": round(n_quad / max_pairs, 4) if max_pairs > 0 else 0.0,
        "penalty_one_hot": round(p_oh, 4),
        "penalty_capacity": round(penalty_capacity, 4),
    }
    return q, var_map, qubo_size


def run_qubo_annealing(
    network: RoadNetwork,
    trips: list[TripRequest],
    *,
    k: int = 4,
    num_steps: int = 600,
    num_reads: int = 3,
    penalty_one_hot: float | None = None,
    penalty_capacity: float = 1.0,
    overload_weight: float = DEFAULT_OVERLOAD_WEIGHT,
    seed: int = 42,
    state: NetworkState | None = None,
    candidate_pool: list[list[PathResult]] | None = None,
    bound_tstt: float | None = None,
) -> SolverResult:
    """Classical simulated annealing on the sparse one-hot + capacity QUBO."""
    t_start = time.perf_counter()
    active_state = state or NetworkState()
    rng = random.Random(seed)
    pool = candidate_pool if candidate_pool is not None else build_candidate_pool(
        network, trips, k=k, state=active_state
    )
    evaluator = _FastEvaluator(network, trips, pool, active_state, overload_weight)
    q, var_map, qubo_size = build_qubo_matrix(
        network,
        trips,
        pool,
        active_state,
        penalty_one_hot=penalty_one_hot,
        penalty_capacity=penalty_capacity,
    )

    n_vars = len(var_map)
    num_trips = len(trips)
    trip_vars: list[list[int]] = [[] for _ in range(num_trips)]
    for vid, (tidx, _) in enumerate(var_map):
        trip_vars[tidx].append(vid)

    # Precompute sparse diagonal and off-diagonal neighbor lists for O(deg) delta E.
    diag = [0.0] * n_vars
    nbrs: list[list[tuple[int, float]]] = [[] for _ in range(n_vars)]
    for (u, v), val in q.items():
        if u == v:
            diag[u] = val
        else:
            nbrs[u].append((v, val))
            nbrs[v].append((u, val))

    def _energy(x: list[int]) -> float:
        total = 0.0
        for (u, v), val in q.items():
            if u == v:
                if x[u]:
                    total += val
            elif x[u] and x[v]:
                total += val
        return total

    def _delta_flip(x: list[int], i: int) -> float:
        sign = -1.0 if x[i] else 1.0
        d_e = diag[i]
        for j, w in nbrs[i]:
            if x[j]:
                d_e += w
        return sign * d_e

    def _decode_and_repair(x: list[int]) -> tuple[list[int], int]:
        assignment: list[int] = []
        violations = 0
        for tidx, vars_for_trip in enumerate(trip_vars):
            if not vars_for_trip:
                assignment.append(0)
                continue
            active = [v for v in vars_for_trip if x[v] == 1]
            if len(active) == 1:
                assignment.append(var_map[active[0]][1])
            else:
                violations += 1
                if active:
                    best_v = min(active, key=lambda vid: diag[vid])
                    assignment.append(var_map[best_v][1])
                else:
                    assignment.append(0)
        return assignment, violations

    # Estimate annealing temperature scale from positive QUBO couplings.
    scale = max(abs(w) for w in q.values()) if q else 1.0
    t_initial = max(scale * 0.5, 1.0)
    t_final = max(scale * 1e-4, 1e-3)
    cool_ratio = (t_final / t_initial) ** (1.0 / max(num_steps - 1, 1)) if num_steps > 1 else 1.0

    best_energy = math.inf
    best_x = [0] * n_vars
    best_assignment = [0] * num_trips
    best_obj, best_tstt = evaluator.score(best_assignment)
    history: list[dict[str, float]] = [
        {"step": 0.0, "best_objective": round(best_obj, 4), "best_tstt": round(best_tstt, 4)}
    ]
    raw_violations_at_best = 0
    step_counter = 0

    for read_idx in range(max(1, num_reads)):
        x = [0] * n_vars
        if read_idx == 0:
            # Read 0 starts from feasible shortest-path one-hot seed.
            for vars_for_trip in trip_vars:
                if vars_for_trip:
                    x[vars_for_trip[0]] = 1
        else:
            for vars_for_trip in trip_vars:
                if vars_for_trip:
                    x[rng.choice(vars_for_trip)] = 1

        curr_e = _energy(x)
        if curr_e < best_energy:
            best_energy = curr_e
            best_x = list(x)

        temp = t_initial
        for step in range(num_steps):
            if n_vars == 0:
                break
            # Alternate feasible one-hot pair swaps and single-bit flips (exact QUBO delta E).
            if rng.random() < 0.75 and num_trips > 0:
                tidx = rng.randrange(num_trips)
                vlist = trip_vars[tidx]
                if len(vlist) >= 2:
                    active_in_trip = [vid for vid in vlist if x[vid] == 1]
                    if len(active_in_trip) == 1:
                        v_off = active_in_trip[0]
                        v_on = rng.choice([vid for vid in vlist if vid != v_off])
                        d1 = _delta_flip(x, v_off)
                        x[v_off] = 0
                        d2 = _delta_flip(x, v_on)
                        d_e = d1 + d2
                        if d_e <= 0.0 or rng.random() < math.exp(-d_e / max(temp, 1e-9)):
                            x[v_on] = 1
                            curr_e += d_e
                        else:
                            x[v_off] = 1
                    else:
                        i = rng.randrange(n_vars)
                        d_e = _delta_flip(x, i)
                        if d_e <= 0.0 or rng.random() < math.exp(-d_e / max(temp, 1e-9)):
                            x[i] ^= 1
                            curr_e += d_e
            else:
                i = rng.randrange(n_vars)
                d_e = _delta_flip(x, i)
                if d_e <= 0.0 or rng.random() < math.exp(-d_e / max(temp, 1e-9)):
                    x[i] ^= 1
                    curr_e += d_e

            if curr_e < best_energy:
                best_energy = curr_e
                best_x = list(x)

            # Evaluate candidate periodically against exact nonlinear BPR to keep global best.
            if (step + 1) % max(1, num_steps // 15) == 0 or step == num_steps - 1:
                step_counter += 1
                cand_assign, viols = _decode_and_repair(x)
                obj, tstt = evaluator.score(cand_assign)
                if obj < best_obj:
                    best_obj, best_tstt = obj, tstt
                    best_assignment = cand_assign
                    raw_violations_at_best = viols
                history.append(
                    {
                        "step": float(step_counter),
                        "best_objective": round(best_obj, 4),
                        "best_tstt": round(best_tstt, 4),
                    }
                )
            temp *= cool_ratio

    # Check the lowest-energy QUBO state itself as well.
    low_e_assign, low_e_viols = _decode_and_repair(best_x)
    low_e_obj, low_e_tstt = evaluator.score(low_e_assign)
    if low_e_obj < best_obj:
        best_obj, best_tstt = low_e_obj, low_e_tstt
        best_assignment = low_e_assign
        raw_violations_at_best = low_e_viols

    chosen = _paths_from_assignment(pool, best_assignment)
    link_volumes, metrics, routes_out = evaluate_assignment(
        network, trips, chosen, active_state, overload_weight=overload_weight
    )
    runtime_ms = round((time.perf_counter() - t_start) * 1000.0, 3)
    gap = gap_percentage(metrics.tstt, bound_tstt) if bound_tstt is not None else None

    return SolverResult(
        algorithm="QUBO",
        label="QUBO Simulated Annealing (classical CPU)",
        execution_mode="classical_cpu",
        runtime_ms=runtime_ms,
        routes=routes_out,
        link_volumes=link_volumes,
        metrics=metrics,
        gap_to_bound_pct=gap,
        convergence_history=history,
        metadata={
            "seed": seed,
            "k": k,
            "num_steps": num_steps,
            "num_reads": num_reads,
            "qubo_size": qubo_size,
            "best_qubo_energy": round(best_energy, 4),
            "raw_one_hot_violations_repaired": raw_violations_at_best,
            "annealer": "self-written Metropolis simulated annealing (classical CPU)",
            "overload_weight": overload_weight,
        },
    )
