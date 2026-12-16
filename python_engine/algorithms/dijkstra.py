"""
Dijkstra shortest path algorithm.
Computes optimal single-source shortest path using a min-heap priority queue.
Compatible with RoadGraph, TrafficNetwork, or dict-based adjacency models.
"""
import heapq
from typing import Dict, Any, List, Optional, Set, Tuple, Union


def _extract_graph_data(
    graph: Any, weight_key: str
) -> Tuple[Optional[str], Dict[Any, List[Dict[str, Any]]], Set[Any]]:
    adj: Dict[Any, List[Dict[str, Any]]] = {}
    nodes: Set[Any] = set()

    if hasattr(graph, "adj") and isinstance(graph.adj, dict):
        if hasattr(graph, "nodes") and isinstance(graph.nodes, dict):
            nodes.update(graph.nodes.keys())
        for u, edge_list in graph.adj.items():
            nodes.add(u)
            adj[u] = []
            for e in edge_list:
                v = e["to"]
                nodes.add(v)
                raw_cost = e.get(weight_key, e.get("base_t0", e.get("distance", 1.0)))
                cost = float(raw_cost)
                if cost < 0:
                    return "invalid_negative_weight", {}, set()
                adj[u].append({
                    "to": v,
                    "id": e.get("id", f"{u}-{v}"),
                    "cost": cost,
                    "distance": float(e.get("distance", 1.0)),
                    "edge": e
                })
        return None, adj, nodes

    if hasattr(graph, "links"):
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
                raw_cost = lnk.get(weight_key, lnk.get("t0", lnk.get("distance", 1.0)))
                cost = float(raw_cost)
            if cost < 0:
                return "invalid_negative_weight", {}, set()
            adj[u].append({
                "to": v,
                "id": lnk["id"],
                "cost": cost,
                "distance": float(lnk.get("distance", round(float(lnk.get("t0", 1.0)) * 0.8, 2))),
                "edge": lnk
            })
        return None, adj, nodes

    if isinstance(graph, dict):
        for u, edge_list in graph.items():
            nodes.add(u)
            adj[u] = []
            for e in edge_list:
                v = e["to"]
                nodes.add(v)
                cost = float(e.get("cost", e.get(weight_key, 1.0)))
                if cost < 0:
                    return "invalid_negative_weight", {}, set()
                adj[u].append({
                    "to": v,
                    "id": e.get("id", f"{u}-{v}"),
                    "cost": cost,
                    "distance": float(e.get("distance", 1.0)),
                    "edge": e
                })
        return None, adj, nodes

    return "unsupported_graph_type", {}, set()


def dijkstra_shortest_path(
    graph: Any,
    start_node: Union[str, int],
    end_node: Union[str, int],
    weight_key: str = "base_t0"
) -> Dict[str, Any]:
    """
    Computes minimum-cost path for non-negative edge weights using Dijkstra's algorithm.
    """
    err, adj, nodes = _extract_graph_data(graph, weight_key)
    if err:
        return {
            "algorithm": "Dijkstra",
            "path": [],
            "edges": [],
            "cost": float("inf"),
            "distance": 0.0,
            "status": err
        }

    if not nodes:
        return {
            "algorithm": "Dijkstra",
            "path": [],
            "edges": [],
            "cost": float("inf"),
            "distance": 0.0,
            "status": "empty_graph"
        }

    if start_node not in nodes or end_node not in nodes:
        return {
            "algorithm": "Dijkstra",
            "path": [],
            "edges": [],
            "cost": float("inf"),
            "distance": 0.0,
            "status": "invalid_node"
        }

    if start_node == end_node:
        return {
            "algorithm": "Dijkstra",
            "path": [start_node],
            "edges": [],
            "cost": 0.0,
            "distance": 0.0,
            "status": "success"
        }

    pq: List[Tuple[float, Union[str, int], List[Any], List[str], float]] = [
        (0.0, start_node, [start_node], [], 0.0)
    ]
    best_costs: Dict[Any, float] = {start_node: 0.0}

    while pq:
        curr_cost, curr_node, path_nodes, path_edges, total_dist = heapq.heappop(pq)

        if curr_cost > best_costs.get(curr_node, float("inf")):
            continue

        if curr_node == end_node:
            return {
                "algorithm": "Dijkstra",
                "path": path_nodes,
                "edges": path_edges,
                "cost": round(curr_cost, 3),
                "distance": round(total_dist, 2),
                "status": "success"
            }

        for neighbor in adj.get(curr_node, []):
            next_node = neighbor["to"]
            edge_cost = neighbor["cost"]
            next_cost = curr_cost + edge_cost

            if next_cost < best_costs.get(next_node, float("inf")):
                best_costs[next_node] = next_cost
                heapq.heappush(pq, (
                    next_cost,
                    next_node,
                    path_nodes + [next_node],
                    path_edges + [neighbor["id"]],
                    total_dist + neighbor.get("distance", 0.0)
                ))

    return {
        "algorithm": "Dijkstra",
        "path": [],
        "edges": [],
        "cost": float("inf"),
        "distance": 0.0,
        "status": "no_path_found"
    }
