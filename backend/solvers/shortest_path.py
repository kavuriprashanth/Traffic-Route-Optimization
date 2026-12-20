"""Exact shortest-path and k-shortest loop-free path solvers.

Implements:
- Dijkstra's algorithm (min-heap, handles zero weights, rejects negative weights).
- A* search with admissible haversine heuristic scaled to free-flow speed on WGS84
  networks, and exact zero heuristic on schematic networks (e.g., Sioux Falls TNTP).
- Yen's algorithm for deterministic k-shortest loop-free (simple) paths.
"""

from __future__ import annotations

import heapq
import math
from weakref import WeakKeyDictionary

from graph.models import RoadNetwork
from solvers.types import NetworkState, PathResult


def _haversine_km(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    earth_r_km = 6371.0
    d_lat = math.radians(lat2 - lat1)
    d_lng = math.radians(lng2 - lng1)
    a = (
        math.sin(d_lat / 2.0) ** 2
        + math.cos(math.radians(lat1))
        * math.cos(math.radians(lat2))
        * math.sin(d_lng / 2.0) ** 2
    )
    return 2.0 * earth_r_km * math.atan2(math.sqrt(a), math.sqrt(max(1.0 - a, 0.0)))


_MAX_SPEED_CACHE: WeakKeyDictionary[RoadNetwork, float] = WeakKeyDictionary()


def _max_effective_speed_km_per_min(network: RoadNetwork) -> float:
    """Upper bound on network link speed (km/min) so A* haversine stays admissible."""
    if network in _MAX_SPEED_CACHE:
        return _MAX_SPEED_CACHE[network]
    max_speed = 0.0
    for link in network.links:
        if link.length_km > 0.0 and link.free_flow_time_min > 0.0:
            speed = link.length_km / link.free_flow_time_min
            if speed > max_speed:
                max_speed = speed
    # Slight safety margin accounts for coordinate/length rounding in OSMnx exports.
    value = max_speed * 1.001 if max_speed > 0.0 else 0.0
    _MAX_SPEED_CACHE[network] = value
    return value


def _reconstruct_path(
    network: RoadNetwork,
    origin: str,
    destination: str,
    prev_node: dict[str, str],
    prev_link: dict[str, str],
    total_cost: float,
    heuristic_used: str,
    expanded: int,
) -> PathResult:
    nodes: list[str] = []
    link_ids: list[str] = []
    curr = destination
    while curr != origin:
        nodes.append(curr)
        link_ids.append(prev_link[curr])
        curr = prev_node[curr]
    nodes.append(origin)
    nodes.reverse()
    link_ids.reverse()

    ff_time = sum(network.link_map[lid].free_flow_time_min for lid in link_ids)
    dist_km = sum(network.link_map[lid].length_km for lid in link_ids)
    return PathResult(
        status="success",
        origin=origin,
        destination=destination,
        nodes=nodes,
        link_ids=link_ids,
        cost=float(total_cost),
        free_flow_time_min=float(ff_time),
        distance_km=float(dist_km),
        heuristic_used=heuristic_used,
        expanded_nodes=expanded,
    )


def _search(
    network: RoadNetwork,
    origin: str,
    destination: str,
    *,
    use_astar: bool,
    link_costs: dict[str, float] | None = None,
    state: NetworkState | None = None,
    blocked_links: set[str] | None = None,
    blocked_nodes: set[str] | None = None,
) -> PathResult:
    if network.node_count == 0:
        return PathResult("empty_graph", origin, destination, [], [], math.inf, math.inf, 0.0)
    if origin not in network.nodes or destination not in network.nodes:
        return PathResult("invalid_node", origin, destination, [], [], math.inf, math.inf, 0.0)
    if blocked_nodes and (origin in blocked_nodes or destination in blocked_nodes):
        return PathResult("no_path_found", origin, destination, [], [], math.inf, math.inf, 0.0)
    if origin == destination:
        h_label = "zero_trivial" if use_astar else "none"
        return PathResult("success", origin, destination, [origin], [], 0.0, 0.0, 0.0, h_label, 0)

    active_state = state or NetworkState()
    skip_links = blocked_links or set()
    skip_nodes = blocked_nodes or set()

    # Determine admissible heuristic for A*.
    heuristic_used = "none"
    max_speed = 0.0
    dest_node = network.nodes[destination]
    if use_astar:
        if network.is_geographic and link_costs is None:
            max_speed = _max_effective_speed_km_per_min(network)
            heuristic_used = "haversine_free_flow" if max_speed > 0.0 else "zero_fallback"
        elif network.is_geographic and link_costs is not None:
            # Verify custom costs are at least free-flow times before activating haversine.
            max_speed = _max_effective_speed_km_per_min(network)
            if max_speed > 0.0 and all(
                link_costs.get(lnk.id, lnk.free_flow_time_min) >= lnk.free_flow_time_min - 1e-9
                for lnk in network.links
            ):
                heuristic_used = "haversine_free_flow"
            else:
                max_speed = 0.0
                heuristic_used = "zero_custom_cost"
        else:
            heuristic_used = "zero_schematic"

    def h(node_id: str) -> float:
        if max_speed <= 0.0:
            return 0.0
        n = network.nodes[node_id]
        return _haversine_km(n.y, n.x, dest_node.y, dest_node.x) / max_speed

    # Validate edge weights lazily only along reachable edges? Reject negative weights upfront
    # for strict Dijkstra/A* precondition soundness on small/medium graphs.
    if link_costs is not None:
        for lid, cost in link_costs.items():
            if cost < 0.0:
                return PathResult(
                    "invalid_negative_weight",
                    origin,
                    destination,
                    [],
                    [],
                    math.inf,
                    math.inf,
                    0.0,
                    heuristic_used,
                    0,
                )

    dist: dict[str, float] = {origin: 0.0}
    prev_node: dict[str, str] = {}
    prev_link: dict[str, str] = {}
    visited: set[str] = set()
    heap: list[tuple[float, float, str]] = [(h(origin), 0.0, origin)]
    expanded = 0

    while heap:
        _, g_curr, u = heapq.heappop(heap)
        if u in visited:
            continue
        visited.add(u)
        expanded += 1

        if u == destination:
            return _reconstruct_path(
                network,
                origin,
                destination,
                prev_node,
                prev_link,
                g_curr,
                heuristic_used,
                expanded,
            )

        for link in network.adj.get(u, ()):
            if link.id in skip_links or active_state.is_blocked(link.id):
                continue
            v = link.to_node
            if v in skip_nodes or v in visited:
                continue

            weight = (
                float(link_costs[link.id])
                if (link_costs is not None and link.id in link_costs)
                else float(link.free_flow_time_min)
            )
            if weight < 0.0:
                return PathResult(
                    "invalid_negative_weight",
                    origin,
                    destination,
                    [],
                    [],
                    math.inf,
                    math.inf,
                    0.0,
                    heuristic_used,
                    expanded,
                )

            tentative = g_curr + weight
            if tentative < dist.get(v, math.inf) - 1e-12:
                dist[v] = tentative
                prev_node[v] = u
                prev_link[v] = link.id
                heapq.heappush(heap, (tentative + h(v), tentative, v))

    return PathResult(
        "no_path_found",
        origin,
        destination,
        [],
        [],
        math.inf,
        math.inf,
        0.0,
        heuristic_used,
        expanded,
    )


def dijkstra_shortest_path(
    network: RoadNetwork,
    origin: str,
    destination: str,
    *,
    link_costs: dict[str, float] | None = None,
    state: NetworkState | None = None,
    blocked_links: set[str] | None = None,
    blocked_nodes: set[str] | None = None,
) -> PathResult:
    """Compute exact shortest path with Dijkstra's algorithm."""
    return _search(
        network,
        origin,
        destination,
        use_astar=False,
        link_costs=link_costs,
        state=state,
        blocked_links=blocked_links,
        blocked_nodes=blocked_nodes,
    )


def astar_shortest_path(
    network: RoadNetwork,
    origin: str,
    destination: str,
    *,
    link_costs: dict[str, float] | None = None,
    state: NetworkState | None = None,
    blocked_links: set[str] | None = None,
    blocked_nodes: set[str] | None = None,
) -> PathResult:
    """Compute exact shortest path with admissible A* search."""
    return _search(
        network,
        origin,
        destination,
        use_astar=True,
        link_costs=link_costs,
        state=state,
        blocked_links=blocked_links,
        blocked_nodes=blocked_nodes,
    )


def yen_k_shortest_paths(
    network: RoadNetwork,
    origin: str,
    destination: str,
    k: int = 4,
    *,
    link_costs: dict[str, float] | None = None,
    state: NetworkState | None = None,
) -> list[PathResult]:
    """Enumerate up to ``k`` distinct loop-free shortest paths using Yen's algorithm."""
    if k <= 0:
        raise ValueError(f"k must be positive, got {k}")

    first = dijkstra_shortest_path(
        network,
        origin,
        destination,
        link_costs=link_costs,
        state=state,
    )
    if first.status != "success":
        return []
    if origin == destination or k == 1:
        return [first]

    shortest_paths: list[PathResult] = [first]
    seen_node_tuples: set[tuple[str, ...]] = {tuple(first.nodes)}
    # Min-heap of (cost, node_tuple, PathResult) for deterministic tie-breaking.
    candidates: list[tuple[float, tuple[str, ...], PathResult]] = []
    queued_tuples: set[tuple[str, ...]] = set()

    def _edge_cost(link_id: str) -> float:
        if link_costs is not None and link_id in link_costs:
            return float(link_costs[link_id])
        return float(network.link_map[link_id].free_flow_time_min)

    for _ in range(1, k):
        prev_path = shortest_paths[-1]
        for spur_idx in range(len(prev_path.nodes) - 1):
            spur_node = prev_path.nodes[spur_idx]
            root_nodes = prev_path.nodes[: spur_idx + 1]
            root_links = prev_path.link_ids[:spur_idx]

            blocked_links: set[str] = set()
            for existing in shortest_paths:
                if existing.nodes[: spur_idx + 1] == root_nodes and spur_idx < len(
                    existing.link_ids
                ):
                    blocked_links.add(existing.link_ids[spur_idx])

            blocked_nodes = set(root_nodes[:-1])
            spur_result = dijkstra_shortest_path(
                network,
                spur_node,
                destination,
                link_costs=link_costs,
                state=state,
                blocked_links=blocked_links,
                blocked_nodes=blocked_nodes,
            )
            if spur_result.status != "success":
                continue

            total_nodes = root_nodes[:-1] + spur_result.nodes
            total_tuple = tuple(total_nodes)
            if total_tuple in seen_node_tuples or total_tuple in queued_tuples:
                continue

            total_links = root_links + spur_result.link_ids
            total_cost = sum(_edge_cost(lid) for lid in total_links)
            ff_time = sum(network.link_map[lid].free_flow_time_min for lid in total_links)
            dist_km = sum(network.link_map[lid].length_km for lid in total_links)

            combined = PathResult(
                status="success",
                origin=origin,
                destination=destination,
                nodes=total_nodes,
                link_ids=total_links,
                cost=float(total_cost),
                free_flow_time_min=float(ff_time),
                distance_km=float(dist_km),
                heuristic_used="yen_k_shortest",
                expanded_nodes=spur_result.expanded_nodes,
            )
            heapq.heappush(candidates, (total_cost, total_tuple, combined))
            queued_tuples.add(total_tuple)

        if not candidates:
            break

        _, next_tuple, next_path = heapq.heappop(candidates)
        seen_node_tuples.add(next_tuple)
        shortest_paths.append(next_path)

    return shortest_paths
