"""
Simulated Quantum Annealing (QUBO) in Python.
Classical simulated annealing approximation of a QUBO traffic assignment Hamiltonian
with explicit QUBO matrix validation, flow-rate unit conversion, and transverse-field schedule.
"""
import math
import random
from typing import Dict, Any, List, Optional, Tuple


def validate_qubo_matrix(q_matrix: List[List[float]]) -> Tuple[bool, str]:
    """
    Validates that a QUBO coefficient matrix Q is non-empty, square, and contains finite numbers.
    """
    if not isinstance(q_matrix, list) or len(q_matrix) == 0:
        return False, "QUBO matrix must be a non-empty 2D list."
    n = len(q_matrix)
    for row in q_matrix:
        if not isinstance(row, list) or len(row) != n:
            return False, "QUBO matrix must be square (NxN)."
        for val in row:
            if not isinstance(val, (int, float)) or isinstance(val, bool) or not math.isfinite(float(val)):
                return False, "QUBO matrix contains non-finite or non-numeric entries."
    return True, "ok"


def evaluate_qubo_binary(q_matrix: List[List[float]], vector: List[int]) -> float:
    """
    Evaluates classical quadratic objective E(x) = x^T Q x for validated QUBO matrix and binary vector x in {0, 1}^N.
    """
    valid, reason = validate_qubo_matrix(q_matrix)
    if not valid:
        raise ValueError(reason)
    n = len(q_matrix)
    if len(vector) != n or any(bit not in (0, 1) for bit in vector):
        raise ValueError("Binary assignment vector must match QUBO dimension and contain only 0/1 values.")
    energy = 0.0
    for i in range(n):
        if vector[i] == 0:
            continue
        for j in range(n):
            if vector[j] == 0:
                continue
            energy += float(q_matrix[i][j])
    return energy


def build_link_qubo_matrix(
    trip_candidates: List[List[Dict[str, Any]]],
    network,
    penalty_lambda: float = 30.0,
    one_hot_penalty: float = 100.0,
    interval_hours: Optional[float] = None
) -> List[List[float]]:
    """
    Constructs an explicit N x N QUBO matrix Q over binary variables x_{v,p} (vehicle v takes candidate path p).
    Encodes:
      1) Free-flow baseline cost on diagonal
      2) One-hot route selection penalty lambda_1 * (sum_p x_{v,p} - 1)^2
      3) Pairwise shared-link flow-rate congestion coupling proportional to 1 / (dt * C_e)^2
    """
    flat_entries: List[Tuple[int, Dict[str, Any], set]] = []
    for v_idx, cands in enumerate(trip_candidates):
        for cand in cands:
            flat_entries.append((v_idx, cand, set(cand.get("link_ids", []))))

    n = len(flat_entries)
    if n == 0:
        return []

    dt = max(
        float(interval_hours if interval_hours is not None else getattr(network, "assignment_interval_hours", 1.0)),
        1e-3,
    )
    cap_map = {l["id"]: network.get_effective_capacity(l) for l in network.links}
    q_mat = [[0.0 for _ in range(n)] for _ in range(n)]

    for i, (v_i, cand_i, links_i) in enumerate(flat_entries):
        q_mat[i][i] += float(cand_i.get("cost", 0.0)) - one_hot_penalty
        for j in range(i, n):
            v_j, _, links_j = flat_entries[j]
            if i != j and v_i == v_j:
                q_mat[i][j] += one_hot_penalty
                q_mat[j][i] += one_hot_penalty
            elif i != j:
                shared = links_i & links_j
                if shared:
                    coupling = sum(
                        penalty_lambda / max((dt * cap_map.get(lid, 40.0)) ** 2, 1.0)
                        for lid in shared
                    )
                    q_mat[i][j] += coupling
                    q_mat[j][i] += coupling

    return q_mat


def run_qubo(
    network,
    vehicle_trips,
    max_steps: int = 35,
    gamma0: float = 4.0,
    temp0: float = 2.5,
    penalty_lambda: float = 30.0,
    seed: Optional[int] = None,
    interval_hours: Optional[float] = None
):
    if not getattr(network, "nodes", None) or not getattr(network, "links", None):
        return {
            "algorithm": "QUBO",
            "name": "Simulated Quantum Annealing (QUBO)",
            "status": "empty_graph",
            "best_fitness": float("inf"),
            "metrics": None,
            "best_routes": [],
            "history": []
        }

    num_vehicles = len(vehicle_trips)
    if num_vehicles == 0:
        return None

    trip_candidates = [
        network.find_candidate_paths(trip["origin"], trip["dest"], 4)
        for trip in vehicle_trips
    ]

    if any(len(c) == 0 for c in trip_candidates):
        return {
            "algorithm": "QUBO",
            "name": "Simulated Quantum Annealing (QUBO)",
            "status": "no_path_found",
            "best_fitness": float("inf"),
            "metrics": None,
            "best_routes": [],
            "history": []
        }

    dt = max(
        float(interval_hours if interval_hours is not None else getattr(network, "assignment_interval_hours", 1.0)),
        1e-3,
    )
    rng = random.Random(seed)
    current_state = [rng.randint(0, len(c) - 1) for c in trip_candidates]

    def eval_energy(state):
        routes = [trip_candidates[v][state[v]] for v in range(num_vehicles)]
        m = network.evaluate_assignment(routes)

        volumes = {l["id"]: 0 for l in network.links}
        for r in routes:
            for lid in r.get("link_ids", []):
                if lid in volumes:
                    volumes[lid] += 1

        quadratic_excess = 0.0
        for l in network.links:
            cap = network.get_effective_capacity(l)
            flow_rate = volumes[l["id"]] / dt
            if flow_rate > cap:
                diff = flow_rate - cap
                quadratic_excess += diff * diff

        energy = m["tstt"] + (quadratic_excess * penalty_lambda) + (m["severe_bottlenecks"] * 15.0)
        return energy, m, routes

    curr_energy, best_metrics, best_routes = eval_energy(current_state)
    best_energy = curr_energy
    history = []

    for step in range(max_steps):
        progress = step / max(max_steps, 1)
        gamma = gamma0 * math.pow(max(0.0, 1.0 - progress), 1.5)
        temp = temp0 * (1.0 - 0.85 * progress)

        for _ in range(num_vehicles):
            v = rng.randint(0, num_vehicles - 1)
            num_opts = len(trip_candidates[v])
            if num_opts <= 1:
                continue

            old_c = current_state[v]
            new_c = rng.randint(0, num_opts - 1)
            if new_c == old_c:
                continue

            current_state[v] = new_c
            cand_energy, cand_m, cand_r = eval_energy(current_state)
            delta_e = cand_energy - curr_energy

            effective_temp = math.sqrt(temp ** 2 + gamma ** 2)
            accept_prob = 1.0 if delta_e < 0 else math.exp(-delta_e / max(effective_temp, 0.001))

            if rng.random() < accept_prob:
                curr_energy = cand_energy
                if cand_energy < best_energy:
                    best_energy = cand_energy
                    best_metrics = cand_m
                    best_routes = cand_r
            else:
                current_state[v] = old_c

        history.append({
            "step": step,
            "best_fitness": round(best_energy, 1),
            "curr_fitness": round(curr_energy, 1),
            "gamma": round(gamma, 3),
            "temp": round(temp, 3),
            "severe_bottlenecks": best_metrics["severe_bottlenecks"],
            "max_vc": best_metrics["max_vc"]
        })

    return {
        "algorithm": "QUBO",
        "name": "Simulated Quantum Annealing (QUBO)",
        "status": "success",
        "best_fitness": best_energy,
        "metrics": best_metrics,
        "best_routes": best_routes,
        "history": history
    }
