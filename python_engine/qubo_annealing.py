"""
Simulated Quantum Annealing (QUBO) in Python.
Classical simulated annealing approximation of a QUBO traffic assignment Hamiltonian
with a decaying transverse field parameter Gamma(t) and thermal schedule.
"""
import math
import random
from typing import Optional


def run_qubo(
    network,
    vehicle_trips,
    max_steps: int = 35,
    gamma0: float = 4.0,
    temp0: float = 2.5,
    penalty_lambda: float = 30.0,
    seed: Optional[int] = None
):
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
            vol = volumes[l["id"]]
            if vol > cap:
                diff = vol - cap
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
