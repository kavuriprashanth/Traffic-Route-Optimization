"""
Traffic Network Model & BPR Latency Engine in Python.
Implements the Sioux Falls 24-node benchmark network, incident/weather capacity scaling,
valid loop-free candidate path enumeration, and BPR assignment evaluation.
"""
import math
from typing import Dict, Any, List, Optional


class TrafficNetwork:
    def __init__(self, name: str = "Sioux Falls Benchmark", assignment_interval_hours: float = 1.0):
        self.name = name
        self.alpha = 0.15
        self.beta = 4.0
        self.weather_factor = 1.0
        self.assignment_interval_hours = max(float(assignment_interval_hours), 1e-3)
        self.incidents: Dict[str, float] = {}  # link_id -> capacity_multiplier

        # Sioux Falls canonical 24-node benchmark network (68 directed links)
        self.nodes: List[int] = list(range(1, 25))
        raw_links = [
            {"id": "1-2", "from": 1, "to": 2, "t0": 6, "capacity": 50},
            {"id": "2-1", "from": 2, "to": 1, "t0": 6, "capacity": 50},
            {"id": "1-3", "from": 1, "to": 3, "t0": 4, "capacity": 45},
            {"id": "3-1", "from": 3, "to": 1, "t0": 4, "capacity": 45},
            {"id": "2-6", "from": 2, "to": 6, "t0": 5, "capacity": 40},
            {"id": "6-2", "from": 6, "to": 2, "t0": 5, "capacity": 40},
            {"id": "3-4", "from": 3, "to": 4, "t0": 4, "capacity": 45},
            {"id": "4-3", "from": 4, "to": 3, "t0": 4, "capacity": 45},
            {"id": "3-12", "from": 3, "to": 12, "t0": 4, "capacity": 45},
            {"id": "12-3", "from": 12, "to": 3, "t0": 4, "capacity": 45},
            {"id": "4-5", "from": 4, "to": 5, "t0": 3, "capacity": 35},
            {"id": "5-4", "from": 5, "to": 4, "t0": 3, "capacity": 35},
            {"id": "4-11", "from": 4, "to": 11, "t0": 6, "capacity": 40},
            {"id": "11-4", "from": 11, "to": 4, "t0": 6, "capacity": 40},
            {"id": "5-6", "from": 5, "to": 6, "t0": 4, "capacity": 35},
            {"id": "6-5", "from": 6, "to": 5, "t0": 4, "capacity": 35},
            {"id": "5-9", "from": 5, "to": 9, "t0": 5, "capacity": 40},
            {"id": "9-5", "from": 9, "to": 5, "t0": 5, "capacity": 40},
            {"id": "6-8", "from": 6, "to": 8, "t0": 4, "capacity": 40},
            {"id": "8-6", "from": 8, "to": 6, "t0": 4, "capacity": 40},
            {"id": "7-8", "from": 7, "to": 8, "t0": 3, "capacity": 60},
            {"id": "8-7", "from": 8, "to": 7, "t0": 3, "capacity": 60},
            {"id": "7-18", "from": 7, "to": 18, "t0": 5, "capacity": 45},
            {"id": "18-7", "from": 18, "to": 7, "t0": 5, "capacity": 45},
            {"id": "8-9", "from": 8, "to": 9, "t0": 6, "capacity": 45},
            {"id": "9-8", "from": 9, "to": 8, "t0": 6, "capacity": 45},
            {"id": "8-16", "from": 8, "to": 16, "t0": 5, "capacity": 50},
            {"id": "16-8", "from": 16, "to": 8, "t0": 5, "capacity": 50},
            {"id": "9-10", "from": 9, "to": 10, "t0": 3, "capacity": 50},
            {"id": "10-9", "from": 10, "to": 9, "t0": 3, "capacity": 50},
            {"id": "10-11", "from": 10, "to": 11, "t0": 4, "capacity": 45},
            {"id": "11-10", "from": 11, "to": 10, "t0": 4, "capacity": 45},
            {"id": "10-15", "from": 10, "to": 15, "t0": 6, "capacity": 40},
            {"id": "15-10", "from": 15, "to": 10, "t0": 6, "capacity": 40},
            {"id": "11-12", "from": 11, "to": 12, "t0": 5, "capacity": 40},
            {"id": "12-11", "from": 12, "to": 11, "t0": 5, "capacity": 40},
            {"id": "12-13", "from": 12, "to": 13, "t0": 6, "capacity": 40},
            {"id": "13-12", "from": 13, "to": 12, "t0": 6, "capacity": 40},
            {"id": "13-14", "from": 13, "to": 14, "t0": 4, "capacity": 45},
            {"id": "14-13", "from": 14, "to": 13, "t0": 4, "capacity": 45},
            {"id": "14-15", "from": 14, "to": 15, "t0": 5, "capacity": 45},
            {"id": "15-14", "from": 15, "to": 14, "t0": 5, "capacity": 45},
            {"id": "15-16", "from": 15, "to": 16, "t0": 4, "capacity": 45},
            {"id": "16-15", "from": 16, "to": 15, "t0": 4, "capacity": 45},
            {"id": "15-19", "from": 15, "to": 19, "t0": 6, "capacity": 40},
            {"id": "19-15", "from": 19, "to": 15, "t0": 6, "capacity": 40},
            {"id": "16-17", "from": 16, "to": 17, "t0": 3, "capacity": 50},
            {"id": "17-16", "from": 17, "to": 16, "t0": 3, "capacity": 50},
            {"id": "16-18", "from": 16, "to": 18, "t0": 4, "capacity": 45},
            {"id": "18-16", "from": 18, "to": 16, "t0": 4, "capacity": 45},
            {"id": "17-19", "from": 17, "to": 19, "t0": 4, "capacity": 40},
            {"id": "19-17", "from": 19, "to": 17, "t0": 4, "capacity": 40},
            {"id": "18-20", "from": 18, "to": 20, "t0": 4, "capacity": 50},
            {"id": "20-18", "from": 20, "to": 18, "t0": 4, "capacity": 50},
            {"id": "19-20", "from": 19, "to": 20, "t0": 4, "capacity": 40},
            {"id": "20-19", "from": 20, "to": 19, "t0": 4, "capacity": 40},
            {"id": "20-21", "from": 20, "to": 21, "t0": 3, "capacity": 50},
            {"id": "21-20", "from": 21, "to": 20, "t0": 3, "capacity": 50},
            {"id": "20-22", "from": 20, "to": 22, "t0": 5, "capacity": 40},
            {"id": "22-20", "from": 22, "to": 20, "t0": 5, "capacity": 40},
            {"id": "21-22", "from": 21, "to": 22, "t0": 3, "capacity": 45},
            {"id": "22-21", "from": 22, "to": 21, "t0": 3, "capacity": 45},
            {"id": "21-24", "from": 21, "to": 24, "t0": 4, "capacity": 45},
            {"id": "24-21", "from": 24, "to": 21, "t0": 4, "capacity": 45},
            {"id": "22-23", "from": 22, "to": 23, "t0": 4, "capacity": 45},
            {"id": "23-22", "from": 23, "to": 22, "t0": 4, "capacity": 45},
            {"id": "23-24", "from": 23, "to": 24, "t0": 3, "capacity": 50},
            {"id": "24-23", "from": 24, "to": 23, "t0": 3, "capacity": 50}
        ]
        self.links: List[Dict[str, Any]] = []
        for lnk in raw_links:
            entry = dict(lnk)
            # Consistent physical link length in km assuming 48 km/h arterial free-flow speed
            entry["distance"] = round(entry["t0"] * 0.8, 2)
            self.links.append(entry)

        self._link_map: Dict[str, Dict[str, Any]] = {l["id"]: l for l in self.links}
        self._adj: Dict[int, List[Dict[str, Any]]] = {}
        for l in self.links:
            self._adj.setdefault(l["from"], []).append(l)

        self._path_cache: Dict[tuple, List[Dict[str, Any]]] = {}

    def has_link(self, link_id: str) -> bool:
        return link_id in self._link_map

    def clear_cache(self) -> None:
        self._path_cache.clear()

    def get_effective_capacity(self, link: Dict[str, Any]) -> float:
        cap = float(link["capacity"]) * max(float(self.weather_factor), 0.4)
        if link["id"] in self.incidents:
            cap *= float(self.incidents[link["id"]])
        return max(cap, 1.0)

    def get_effective_edge_t0(self, link: Dict[str, Any]) -> float:
        """Base travel time scaled when weather or incidents drastically cut capacity."""
        t0 = float(link["t0"])
        inc_factor = float(self.incidents.get(link["id"], 1.0))
        weather_penalty = 1.0 / max(float(self.weather_factor), 0.4)
        if inc_factor <= 0.0:
            return t0 * 100.0 * weather_penalty
        return t0 * weather_penalty * (1.0 / max(inc_factor, 0.05) if inc_factor < 1.0 else 1.0)

    def vehicles_to_flow_rate(self, vehicle_count: float, interval_hours: Optional[float] = None) -> float:
        """Converts discrete vehicle trips within an assignment window to flow rate (veh / period)."""
        dt = max(float(interval_hours if interval_hours is not None else self.assignment_interval_hours), 1e-3)
        return float(vehicle_count) / dt

    def get_link_travel_time(self, link: Dict[str, Any], vehicle_count: float, interval_hours: Optional[float] = None) -> float:
        cap = self.get_effective_capacity(link)
        flow_rate = self.vehicles_to_flow_rate(vehicle_count, interval_hours)
        vc = flow_rate / cap
        return float(link["t0"]) * (1.0 + self.alpha * math.pow(vc, self.beta))

    def find_candidate_paths(self, origin: int, dest: int, k: int = 4) -> List[Dict[str, Any]]:
        """
        Enumerates up to k loop-free candidate paths ordered by free-flow travel time.
        Returns [] when origin/dest are invalid or unreachable (never fabricates fake edges).
        """
        if origin not in self.nodes or dest not in self.nodes:
            return []
        if origin == dest:
            return [{"nodes": [origin], "link_ids": [], "cost": 0.0, "distance": 0.0, "base_t0": 0.0}]

        inc_sig = tuple(sorted(self.incidents.items()))
        key = (origin, dest, k, round(self.weather_factor, 3), inc_sig)
        if key in self._path_cache:
            return self._path_cache[key]

        max_depth = min(len(self.nodes), 16)
        paths: List[Dict[str, Any]] = []
        visited = {origin}

        def dfs(curr: int, target: int, curr_path: List[int], curr_links: List[str], curr_cost: float, curr_dist: float, depth: int):
            if len(paths) >= max(k * 4, 16) or depth > max_depth:
                return
            if curr == target:
                paths.append({
                    "nodes": list(curr_path),
                    "link_ids": list(curr_links),
                    "cost": round(curr_cost, 3),
                    "base_t0": round(curr_cost, 3),
                    "distance": round(curr_dist, 2)
                })
                return

            outbound = [l for l in self._adj.get(curr, []) if l["to"] not in visited]
            outbound.sort(key=lambda x: x["t0"])
            for lnk in outbound:
                visited.add(lnk["to"])
                curr_path.append(lnk["to"])
                curr_links.append(lnk["id"])
                dfs(
                    lnk["to"],
                    target,
                    curr_path,
                    curr_links,
                    curr_cost + float(lnk["t0"]),
                    curr_dist + float(lnk["distance"]),
                    depth + 1
                )
                curr_links.pop()
                curr_path.pop()
                visited.remove(lnk["to"])

        dfs(origin, dest, [origin], [], 0.0, 0.0, 0)
        paths.sort(key=lambda p: p["cost"])
        selected = paths[:max(k, 1)]
        self._path_cache[key] = selected
        return selected

    def evaluate_assignment(self, vehicle_routes: List[Optional[Dict[str, Any]]]) -> Dict[str, Any]:
        volumes = {l["id"]: 0 for l in self.links}
        valid_routes = 0
        for r in vehicle_routes:
            if not r or not r.get("nodes"):
                continue
            valid_routes += 1
            for lid in r.get("link_ids", []):
                if lid in volumes:
                    volumes[lid] += 1

        tstt = 0.0
        max_vc = 0.0
        severe_count = 0
        free_flow_tstt = 0.0
        total_distance_km = 0.0

        for link in self.links:
            v_count = volumes[link["id"]]
            flow_rate = self.vehicles_to_flow_rate(v_count)
            c = self.get_effective_capacity(link)
            vc = flow_rate / c
            tt = self.get_link_travel_time(link, v_count)
            if vc > max_vc:
                max_vc = vc
            if vc >= 1.0:
                severe_count += 1
            tstt += v_count * tt
            free_flow_tstt += v_count * float(link["t0"])
            total_distance_km += v_count * float(link["distance"])

        n_veh = max(valid_routes, 1)
        avg_tt = tstt / n_veh
        delay = max(0.0, tstt - free_flow_tstt)
        co2_kg = ((total_distance_km * 120.0) + (delay * 32.0)) / 1000.0
        valid_pct = round((valid_routes / max(len(vehicle_routes), 1)) * 100.0, 1)

        return {
            "tstt": round(tstt, 1),
            "avg_travel_time": round(avg_tt, 2),
            "total_distance_km": round(total_distance_km, 1),
            "max_vc": round(max_vc, 2),
            "severe_bottlenecks": severe_count,
            "co2_kg": round(co2_kg, 1),
            "delay_mins": round(delay, 1),
            "valid_route_pct": valid_pct
        }
