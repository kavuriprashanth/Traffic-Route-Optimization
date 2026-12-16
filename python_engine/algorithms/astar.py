"""
A* (A-Star) heuristic search algorithm.
Finds the minimum-cost path between start_node and end_node using an admissible heuristic.
"""
import math
import heapq
from typing import Dict, Any, List, Optional, Callable, Set, Tuple, Union


def _haversine_distance(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    R = 6371.0
    d_lat = math.radians(lat2 - lat1)
    d_lon = math.radians(lon2 - lon1)
    a = (
        math.sin(d_lat / 2.0) ** 2
        + math.cos(math.radians(lat1)) * math.cos(math.radians(lat2)) * math.sin(d_lon / 2.0) ** 2
    )
    a = min(1.0, max(0.0, a))
    c = 2.0 * math.atan2(math.sqrt(a), math.sqrt(1.0 - a))
    return R * c


def astar_shortest_path(
    graph: Any,
    start_node: Union[str, int],
    end_node: Union[str, int],
    weight_key: str = "base_t0",
    heuristic_fn: Optional[Callable[[Union[str, int], Union[str, int]], float]] = None
) -> Dict[str, Any]:
    """
    Computes heuristic-guided shortest path between start_node and end_node.
    Validates non-negative weights and keeps built-in heuristics unit-consistent and admissible.
    """
    adj: Dict[Any, List[Dict[str, Any]]] = {}
    nodes: Set[Any] = set()
    node_coords: Dict[Any, Tuple[float, float]] = {}

    if hasattr(graph, "adj") and isinstance(graph.adj, dict):
        if hasattr(graph, "nodes") and isinstance(graph.nodes, dict):
            nodes.update(graph.nodes.keys())
            for nid, nd in graph.nodes.items():
                if "lat" in nd and "lng" in nd:
                    node_coords[nid] = (float(nd["lat"]), float(nd["lng"]))
        for u, edge_list in graph.adj.items():
            nodes.add(u)
            adj[u] = []
            for e in edge_list:
                v = e["to"]
                nodes.add(v)
                cost = float(e.get(weight_key, e.get("base_t0", e.get("distance", 1.0))))
                if cost < 0:
                    return {
                        "algorithm": "A*",
                        "path": [],
                        "edges": [],
                        "cost": float("inf"),
                        "distance": 0.0,
                        "status": "invalid_negative_weight"
                    }
                adj[u].append({
                    "to": v,
                    "id": e.get("id", f"{u}-{v}"),
                    "cost": cost,
                    "distance": float(e.get("distance", 1.0)),
                    "edge": e
                })
    elif hasattr(graph, "links"):
        if hasattr(graph, "nodes") and isinstance(graph.nodes, list):
            nodes.update(graph.nodes)
        for lnk in graph.links:
            u, v = lnk["from"], lnk["to"]
            nodes.add(u)
            nodes.add(v)
            adj.setdefault(u, [])
            if weight_key == "effective_t0" and hasattr(graph, "get_effective_edge_t0"):
                cost = float(graph.get_effective_edge_t0(lnk))
            else:
                cost = float(lnk.get(weight_key, lnk.get("t0", lnk.get("distance", 1.0))))
            if cost < 0:
                return {
                    "algorithm": "A*",
                    "path": [],
                    "edges": [],
                    "cost": float("inf"),
                    "distance": 0.0,
                    "status": "invalid_negative_weight"
                }
            adj[u].append({
                "to": v,
                "id": lnk["id"],
                "cost": cost,
                "distance": float(lnk.get("distance", round(float(lnk.get("t0", 1.0)) * 0.8, 2))),
                "edge": lnk
            })
    elif isinstance(graph, dict):
        for u, edge_list in graph.items():
            nodes.add(u)
            adj[u] = []
            for e in edge_list:
                v = e["to"]
                nodes.add(v)
                cost = float(e.get("cost", e.get(weight_key, 1.0)))
                if cost < 0:
                    return {
                        "algorithm": "A*",
                        "path": [],
                        "edges": [],
                        "cost": float("inf"),
                        "distance": 0.0,
                        "status": "invalid_negative_weight"
                    }
                adj[u].append({
                    "to": v,
                    "id": e.get("id", f"{u}-{v}"),
                    "cost": cost,
                    "distance": float(e.get("distance", 1.0)),
                    "edge": e
                })
    else:
        return {
            "algorithm": "A*",
            "path": [],
            "edges": [],
            "cost": float("inf"),
            "distance": 0.0,
            "status": "unsupported_graph_type"
        }

    if not nodes:
        return {
            "algorithm": "A*",
            "path": [],
            "edges": [],
            "cost": float("inf"),
            "distance": 0.0,
            "status": "empty_graph"
        }

    if start_node not in nodes or end_node not in nodes:
        return {
            "algorithm": "A*",
            "path": [],
            "edges": [],
            "cost": float("inf"),
            "distance": 0.0,
            "status": "invalid_node"
        }

    if start_node == end_node:
        return {
            "algorithm": "A*",
            "path": [start_node],
            "edges": [],
            "cost": 0.0,
            "distance": 0.0,
            "status": "success"
        }

    def default_heuristic(u: Any, v: Any) -> float:
        if heuristic_fn:
            return max(0.0, float(heuristic_fn(u, v)))
        if u in node_coords and v in node_coords:
            lat1, lng1 = node_coords[u]
            lat2, lng2 = node_coords[v]
            dist_km = _haversine_distance(lat1, lng1, lat2, lng2)
            if weight_key == "distance":
                return dist_km
            if weight_key in ("base_t0", "t0", "effective_t0"):
                # Admissible lower bound assuming max free-flow corridor speed <= 120 km/h
                return (dist_km / 120.0) * 60.0
        return 0.0

    h_start = default_heuristic(start_node, end_node)
    pq: List[Tuple[float, float, Union[str, int], List[Any], List[str], float]] = [
        (h_start, 0.0, start_node, [start_node], [], 0.0)
    ]
    best_g: Dict[Any, float] = {start_node: 0.0}

    while pq:
        _f_score, g_score, curr_node, path_nodes, path_edges, total_dist = heapq.heappop(pq)

        if g_score > best_g.get(curr_node, float("inf")):
            continue

        if curr_node == end_node:
            return {
                "algorithm": "A*",
                "path": path_nodes,
                "edges": path_edges,
                "cost": round(g_score, 3),
                "distance": round(total_dist, 2),
                "status": "success"
            }

        for neighbor in adj.get(curr_node, []):
            next_node = neighbor["to"]
            edge_cost = neighbor["cost"]
            tentative_g = g_score + edge_cost

            if tentative_g < best_g.get(next_node, float("inf")):
                best_g[next_node] = tentative_g
                h_cost = default_heuristic(next_node, end_node)
                heapq.heappush(pq, (
                    tentative_g + h_cost,
                    tentative_g,
                    next_node,
                    path_nodes + [next_node],
                    path_edges + [neighbor["id"]],
                    total_dist + neighbor.get("distance", 0.0)
                ))

    return {
        "algorithm": "A*",
        "path": [],
        "edges": [],
        "cost": float("inf"),
        "distance": 0.0,
        "status": "no_path_found"
    }
