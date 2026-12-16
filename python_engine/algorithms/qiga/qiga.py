"""
Quantum-Inspired Genetic Algorithm (QIGA) main optimization routine.
Executes classical quantum-inspired weighted multi-objective routing using
Q-bit phase representation, Quantum Rotation Gates, and seeded Quantum Mutation.
"""
import math
import random
from typing import Dict, Any, List, Optional, Tuple, Union

from .fitness import evaluate_fitness, DEFAULT_WEIGHTS
from .probability_update import apply_categorical_rotation
from .mutation import apply_quantum_mutation


def _validate_and_index_edges(graph: Any) -> Tuple[Dict[Tuple[Any, Any], Dict[str, Any]], set]:
    edge_lookup: Dict[Tuple[Any, Any], Dict[str, Any]] = {}
    nodes = set()

    if hasattr(graph, "adj") and isinstance(graph.adj, dict):
        if hasattr(graph, "nodes") and isinstance(graph.nodes, dict):
            nodes.update(graph.nodes.keys())
        for u, edge_list in graph.adj.items():
            nodes.add(u)
            for e in edge_list:
                v = e["to"]
                nodes.add(v)
                edge_lookup[(u, v)] = e
    elif hasattr(graph, "links"):
        if hasattr(graph, "nodes") and isinstance(graph.nodes, list):
            nodes.update(graph.nodes)
        for lnk in graph.links:
            u, v = lnk["from"], lnk["to"]
            nodes.add(u)
            nodes.add(v)
            edge_lookup[(u, v)] = lnk
    return edge_lookup, nodes


def _extract_candidate_paths(graph: Any, origin: Any, destination: Any, max_paths: int = 6) -> List[Dict[str, Any]]:
    """
    Finds up to max_paths valid, loop-free candidate paths between origin and destination.
    Returns [] when no valid path exists (never fabricates nonexistent direct links).
    """
    edge_lookup, nodes = _validate_and_index_edges(graph)
    if not nodes or origin not in nodes or destination not in nodes:
        return []

    if origin == destination:
        return [{
            "nodes": [origin],
            "link_ids": [],
            "distance": 0.0,
            "base_t0": 0.0
        }]

    if hasattr(graph, "find_candidate_paths"):
        found = graph.find_candidate_paths(origin, destination, max_paths)
        valid_found = []
        for p in found:
            p_nodes = p.get("nodes", [])
            if len(p_nodes) >= 2 and all((p_nodes[i], p_nodes[i + 1]) in edge_lookup for i in range(len(p_nodes) - 1)):
                valid_found.append(p)
        return valid_found

    adj = getattr(graph, "adj", {})
    paths: List[Dict[str, Any]] = []
    visited = {origin}
    max_depth = min(max(len(nodes), 1), 16)

    def dfs(curr, target, curr_nodes, curr_edges, curr_dist, curr_time, depth):
        if len(paths) >= max(max_paths * 3, 12) or depth > max_depth:
            return
        if curr == target:
            paths.append({
                "nodes": list(curr_nodes),
                "link_ids": list(curr_edges),
                "distance": round(curr_dist, 3),
                "base_t0": round(curr_time, 3)
            })
            return

        for edge in adj.get(curr, []):
            nxt = edge["to"]
            if nxt not in visited:
                visited.add(nxt)
                curr_nodes.append(nxt)
                curr_edges.append(edge.get("id", f"{curr}-{nxt}"))
                dfs(
                    nxt,
                    target,
                    curr_nodes,
                    curr_edges,
                    curr_dist + float(edge.get("distance", 1.0)),
                    curr_time + float(edge.get("base_t0", edge.get("t0", 1.0))),
                    depth + 1
                )
                curr_edges.pop()
                curr_nodes.pop()
                visited.remove(nxt)

    dfs(origin, destination, [origin], [], 0.0, 0.0, 0)
    paths.sort(key=lambda p: p.get("base_t0", 0.0))
    return paths[:max_paths]


def _compute_path_metrics(graph: Any, cand: Dict[str, Any], edge_lookup: Dict[Tuple[Any, Any], Dict[str, Any]]) -> Dict[str, Any]:
    """
    Computes real route metrics directly from traversed graph edges, capacities, weather, and incidents.
    """
    nodes = cand.get("nodes", [])
    total_time = 0.0
    total_dist = 0.0
    max_vc = 0.0
    bottlenecks = 0

    incidents = getattr(graph, "incidents", {}) or {}
    weather_factor = max(float(getattr(graph, "weather_factor", 1.0)), 0.4)
    alpha = float(getattr(graph, "alpha", 0.15))
    beta = float(getattr(graph, "beta", 4.0))

    for i in range(len(nodes) - 1):
        edge = edge_lookup.get((nodes[i], nodes[i + 1]))
        if not edge:
            continue
        lid = edge.get("id", f"{nodes[i]}-{nodes[i + 1]}")
        t0 = float(edge.get("base_t0", edge.get("t0", 1.0)))
        dist = float(edge.get("distance", round(t0 * 0.8, 2)))
        cap = float(edge.get("capacity", 45.0)) * weather_factor

        inc_val = incidents.get(lid)
        if inc_val is not None:
            inc_factor = float(inc_val["factor"]) if isinstance(inc_val, dict) else float(inc_val)
            cap *= max(inc_factor, 0.05)

        cap = max(cap, 1.0)
        # Estimate nominal corridor flow proportional to design capacity when single-route optimizing
        nominal_vol = float(edge.get("capacity", 45.0)) * 0.55
        vc = nominal_vol / cap
        travel_time = t0 * (1.0 + alpha * (vc ** beta))

        total_time += travel_time
        total_dist += dist
        if vc > max_vc:
            max_vc = vc
        if vc >= 1.0:
            bottlenecks += 1

    delay = max(0.0, total_time - float(cand.get("base_t0", cand.get("cost", total_time))))
    fuel_litres = (total_dist * 0.072) + (delay * 0.028)
    co2_kg = fuel_litres * 2.31

    return {
        "travelTimeMins": round(total_time, 2),
        "distanceKm": round(total_dist, 2),
        "maxVcRatio": round(max_vc, 2),
        "severeBottlenecks": bottlenecks,
        "fuelLitres": round(fuel_litres, 2),
        "co2Kg": round(co2_kg, 2)
    }


def qiga_optimize(
    graph: Any,
    origin: Union[str, int],
    destination: Union[str, int],
    weights: Optional[Dict[str, float]] = None,
    pop_size: int = 20,
    max_generations: int = 30,
    delta_theta_base: float = 0.04 * math.pi,
    seed: Optional[int] = None
) -> Dict[str, Any]:
    """
    Executes weighted multi-objective traffic routing optimization using QIGA.
    Supports an optional random seed for reproducible evaluation.
    """
    edge_lookup, nodes = _validate_and_index_edges(graph)
    if not nodes:
        return {
            "algorithm": "QIGA",
            "name": "Quantum-Inspired Genetic Algorithm",
            "best_route": None,
            "fitness": float("inf"),
            "metrics": {},
            "history": [],
            "status": "empty_graph"
        }

    if origin not in nodes or destination not in nodes:
        return {
            "algorithm": "QIGA",
            "name": "Quantum-Inspired Genetic Algorithm",
            "best_route": None,
            "fitness": float("inf"),
            "metrics": {},
            "history": [],
            "status": "invalid_node"
        }

    candidate_paths = _extract_candidate_paths(graph, origin, destination, max_paths=6)
    num_candidates = len(candidate_paths)

    if num_candidates == 0:
        return {
            "algorithm": "QIGA",
            "name": "Quantum-Inspired Genetic Algorithm",
            "best_route": None,
            "fitness": float("inf"),
            "metrics": {},
            "history": [],
            "status": "no_path_found"
        }

    active_weights = dict(DEFAULT_WEIGHTS)
    if weights:
        active_weights.update(weights)

    candidate_metrics = [_compute_path_metrics(graph, c, edge_lookup) for c in candidate_paths]
    baselines = {
        "max_time": max((m["travelTimeMins"] for m in candidate_metrics), default=1.0) or 1.0,
        "max_vc": max((m["maxVcRatio"] for m in candidate_metrics), default=1.0) or 1.0,
        "max_distance": max((m["distanceKm"] for m in candidate_metrics), default=1.0) or 1.0,
        "max_fuel": max((m["fuelLitres"] for m in candidate_metrics), default=1.0) or 1.0,
        "max_co2": max((m["co2Kg"] for m in candidate_metrics), default=1.0) or 1.0,
    }

    if num_candidates == 1:
        single_metrics = candidate_metrics[0]
        single_fit = evaluate_fitness(single_metrics, active_weights, baselines=baselines)
        return {
            "algorithm": "QIGA",
            "name": "Quantum-Inspired Genetic Algorithm",
            "best_route": candidate_paths[0],
            "fitness": single_fit,
            "metrics": single_metrics,
            "history": [{
                "generation": 0,
                "best_fitness": single_fit,
                "avg_fitness": single_fit,
                "best_candidate_idx": 0
            }],
            "status": "success"
        }

    rng = random.Random(seed)
    population_angles = [
        [math.pi / 4.0 for _ in range(num_candidates)]
        for _ in range(pop_size)
    ]

    global_best_fitness = float("inf")
    global_best_path = candidate_paths[0]
    global_best_metrics = candidate_metrics[0]
    global_best_idx = 0
    history = []

    for gen in range(max_generations):
        progress = gen / max(max_generations, 1)
        current_delta = delta_theta_base * (1.0 - 0.7 * progress)

        gen_fitnesses = []
        observed_indices = []

        for p in range(pop_size):
            angles = population_angles[p]
            probs = [math.sin(th) ** 2 for th in angles]
            total_p = sum(probs) or 1.0

            r = rng.random() * total_p
            cum = 0.0
            chosen_idx = 0
            for k, pr in enumerate(probs):
                cum += pr
                if r <= cum:
                    chosen_idx = k
                    break

            observed_indices.append(chosen_idx)
            cand = candidate_paths[chosen_idx]
            cand_metrics = candidate_metrics[chosen_idx]

            fitness = evaluate_fitness(cand_metrics, active_weights, baselines=baselines)
            gen_fitnesses.append(fitness)

            if fitness < global_best_fitness:
                global_best_fitness = fitness
                global_best_path = cand
                global_best_metrics = cand_metrics
                global_best_idx = chosen_idx

        avg_fitness = sum(gen_fitnesses) / max(pop_size, 1)
        history.append({
            "generation": gen,
            "best_fitness": round(global_best_fitness, 4),
            "avg_fitness": round(avg_fitness, 4),
            "best_candidate_idx": global_best_idx
        })

        for p in range(pop_size):
            population_angles[p] = apply_categorical_rotation(
                population_angles[p],
                chosen_idx=observed_indices[p],
                best_idx=global_best_idx,
                delta_theta=current_delta
            )
            if rng.random() < 0.05:
                population_angles[p] = apply_quantum_mutation(
                    population_angles[p],
                    mutation_rate=0.05,
                    rng=rng
                )

    return {
        "algorithm": "QIGA",
        "name": "Quantum-Inspired Genetic Algorithm",
        "best_route": global_best_path,
        "fitness": round(global_best_fitness, 4),
        "metrics": global_best_metrics,
        "history": history,
        "status": "success"
    }
