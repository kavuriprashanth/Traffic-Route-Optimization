"""
Classical Genetic Algorithm and true Dijkstra baseline in Python.
"""
import random
from typing import Optional
from algorithms.dijkstra import dijkstra_shortest_path


def run_classical_ga(
    network,
    vehicle_trips,
    pop_size: int = 20,
    max_generations: int = 25,
    crossover_rate: float = 0.8,
    mutation_rate: float = 0.1,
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
            "algorithm": "CGA",
            "name": "Classical Genetic Algorithm",
            "status": "no_path_found",
            "best_fitness": float("inf"),
            "metrics": None,
            "best_routes": [],
            "history": []
        }

    rng = random.Random(seed)
    population = [
        [rng.randint(0, len(trip_candidates[v]) - 1) for v in range(num_vehicles)]
        for _ in range(pop_size)
    ]

    global_best_fitness = float("inf")
    global_best_metrics = None
    global_best_routes = None
    history = []

    for gen in range(max_generations):
        evaluated = []
        for chrom in population:
            routes = [trip_candidates[v][chrom[v]] for v in range(num_vehicles)]
            m = network.evaluate_assignment(routes)
            fitness = m["tstt"] + (m["severe_bottlenecks"] * 25.0)
            evaluated.append((chrom, fitness, m, routes))

            if fitness < global_best_fitness:
                global_best_fitness = fitness
                global_best_metrics = m
                global_best_routes = routes

        avg_fitness = sum(e[1] for e in evaluated) / max(pop_size, 1)
        history.append({
            "gen": gen,
            "best_fitness": round(global_best_fitness, 1),
            "avg_fitness": round(avg_fitness, 1),
            "severe_bottlenecks": global_best_metrics["severe_bottlenecks"] if global_best_metrics else 0,
            "max_vc": global_best_metrics["max_vc"] if global_best_metrics else 0
        })

        def tournament():
            i1 = rng.randint(0, pop_size - 1)
            i2 = rng.randint(0, pop_size - 1)
            return evaluated[i1][0] if evaluated[i1][1] < evaluated[i2][1] else evaluated[i2][0]

        next_gen = []
        while len(next_gen) < pop_size:
            p1 = tournament()
            p2 = tournament()
            c1, c2 = list(p1), list(p2)
            if rng.random() < crossover_rate and num_vehicles > 1:
                split = rng.randint(0, num_vehicles - 1)
                c1 = p1[:split] + p2[split:]
                c2 = p2[:split] + p1[split:]

            def mutate(c):
                return [
                    rng.randint(0, len(trip_candidates[v]) - 1) if rng.random() < mutation_rate else gene
                    for v, gene in enumerate(c)
                ]

            next_gen.append(mutate(c1))
            if len(next_gen) < pop_size:
                next_gen.append(mutate(c2))

        population = next_gen

    return {
        "algorithm": "CGA",
        "name": "Classical Genetic Algorithm",
        "status": "success",
        "best_fitness": global_best_fitness,
        "metrics": global_best_metrics,
        "best_routes": global_best_routes,
        "history": history
    }


def run_dijkstra(network, vehicle_trips):
    """
    Runs true shortest-path Dijkstra per unique OD pair (incident/weather aware)
    and evaluates the resulting multi-vehicle BPR flow assignment.
    """
    if not vehicle_trips:
        return None

    od_cache = {}
    routes = []
    for trip in vehicle_trips:
        key = (trip["origin"], trip["dest"])
        if key not in od_cache:
            res = dijkstra_shortest_path(network, trip["origin"], trip["dest"], weight_key="effective_t0")
            if res["status"] == "success":
                od_cache[key] = {
                    "nodes": res["path"],
                    "link_ids": res["edges"],
                    "cost": res["cost"],
                    "distance": res["distance"]
                }
            else:
                od_cache[key] = None
        routes.append(od_cache[key])

    m = network.evaluate_assignment(routes)
    return {
        "algorithm": "DIJKSTRA",
        "name": "Classical Dijkstra (Greedy)",
        "status": "success" if m["valid_route_pct"] == 100.0 else "partial_or_unreachable",
        "best_fitness": m["tstt"],
        "metrics": m
    }
