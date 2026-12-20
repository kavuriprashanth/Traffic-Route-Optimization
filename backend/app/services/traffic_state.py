"""Shared-graph simulated BPR traffic state and incident manager.

All traffic values are **simulated** using a deterministic bimodal diurnal demand
curve and the Bureau of Public Roads (BPR) latency formula on the shared Hyderabad
OSMnx graph. Nothing in this module represents a live traffic sensor feed.
"""

from __future__ import annotations

import math
import threading
import uuid
import zlib
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any

from graph.bpr import bpr_travel_time, classify_vc, effective_capacity
from graph.loader import load_network
from graph.models import LinkData, RoadNetwork
from solvers.types import NetworkState

BAND_COLORS: dict[str, str] = {
    "free": "#16A34A",
    "moderate": "#D97706",
    "heavy": "#EA580C",
    "severe": "#DC2626",
}

HIGHWAY_BASE_LOAD: dict[str, float] = {
    "motorway": 0.72,
    "motorway_link": 0.68,
    "trunk": 0.80,
    "trunk_link": 0.70,
    "primary": 0.82,
    "primary_link": 0.66,
    "secondary": 0.62,
    "secondary_link": 0.54,
    "tertiary": 0.44,
    "tertiary_link": 0.38,
}


def diurnal_load_factor(hour: float) -> float:
    """Deterministic bimodal demand curve peaking at 09:00 and 17:30."""
    h = float(hour) % 24.0
    morning = 0.62 * math.exp(-((h - 9.0) ** 2) / (2.0 * 1.9**2))
    evening = 0.78 * math.exp(-((h - 17.5) ** 2) / (2.0 * 2.1**2))
    midday = 0.25 * math.exp(-((h - 13.5) ** 2) / (2.0 * 3.2**2))
    return min(1.0, max(0.20, 0.22 + morning + evening + midday))


def _deterministic_jitter(link_id: str) -> float:
    """Stable hash-based modifier in [-0.14, +0.16] (never uses random)."""
    crc = zlib.crc32(link_id.encode("utf-8")) % 1000
    return (crc / 1000.0) * 0.30 - 0.14


@dataclass(slots=True)
class IncidentRecord:
    id: str
    network_id: str
    link_id: str
    label: str
    incident_type: str
    capacity_multiplier: float
    lat: float | None
    lng: float | None
    road_name: str | None
    created_at: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "network_id": self.network_id,
            "link_id": self.link_id,
            "label": self.label,
            "incident_type": self.incident_type,
            "capacity_multiplier": self.capacity_multiplier,
            "lat": self.lat,
            "lng": self.lng,
            "road_name": self.road_name,
            "created_at": self.created_at,
        }


class _SpatialEdgeIndex:
    """Grid-bucket index mapping (lat, lng) points to nearby Hyderabad graph links."""

    def __init__(self, network: RoadNetwork, cell_size: float = 0.005) -> None:
        self.cell_size = cell_size
        self.buckets: dict[tuple[int, int], list[tuple[float, float, LinkData]]] = {}
        for link in network.links:
            if not link.geometry:
                continue
            mid = link.geometry[len(link.geometry) // 2]
            lat, lng = float(mid[0]), float(mid[1])
            key = (int(math.floor(lat / cell_size)), int(math.floor(lng / cell_size)))
            self.buckets.setdefault(key, []).append((lat, lng, link))

    def nearest(self, lat: float, lng: float, max_dist_deg: float = 0.01) -> LinkData | None:
        cx = int(math.floor(lat / self.cell_size))
        cy = int(math.floor(lng / self.cell_size))
        best_link: LinkData | None = None
        best_d2 = max_dist_deg * max_dist_deg

        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                for mlat, mlng, lnk in self.buckets.get((cx + dx, cy + dy), ()):
                    d2 = (mlat - lat) ** 2 + (mlng - lng) ** 2
                    if d2 < best_d2:
                        best_d2 = d2
                        best_link = lnk
        return best_link


class TrafficStateManager:
    """Thread-safe shared simulation state for Hyderabad and Sioux Falls."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self.hour: float = 17.5
        self.weather_factor: float = 1.0
        self.demand_multiplier: float = 1.0
        self._incidents: dict[str, IncidentRecord] = {}
        self._hyd_index: _SpatialEdgeIndex | None = None

    def _get_hyd_index(self) -> _SpatialEdgeIndex:
        if self._hyd_index is None:
            hyd = load_network("hyderabad")
            self._hyd_index = _SpatialEdgeIndex(hyd)
        return self._hyd_index

    def get_network_state(self, network_id: str) -> NetworkState:
        with self._lock:
            inc_map: dict[str, float] = {}
            for rec in self._incidents.values():
                if rec.network_id != network_id:
                    continue
                prev = inc_map.get(rec.link_id, 1.0)
                inc_map[rec.link_id] = min(prev, rec.capacity_multiplier)
            return NetworkState(weather_factor=self.weather_factor, incidents=inc_map)

    def update(
        self,
        *,
        hour: float | None = None,
        weather_factor: float | None = None,
        demand_multiplier: float | None = None,
    ) -> None:
        with self._lock:
            if hour is not None:
                self.hour = float(hour)
            if weather_factor is not None:
                self.weather_factor = float(weather_factor)
            if demand_multiplier is not None:
                self.demand_multiplier = float(demand_multiplier)

    def add_incident(
        self,
        *,
        network_id: str,
        link_id: str,
        label: str,
        incident_type: str,
        capacity_multiplier: float,
    ) -> IncidentRecord:
        net = load_network(network_id)
        if link_id not in net.link_map:
            raise KeyError(f"Unknown link_id {link_id!r} for network {network_id!r}")

        link = net.link_map[link_id]
        lat: float | None = None
        lng: float | None = None
        if net.is_geographic and link.geometry:
            mid = link.geometry[len(link.geometry) // 2]
            lat, lng = float(mid[0]), float(mid[1])

        record = IncidentRecord(
            id=uuid.uuid4().hex[:10],
            network_id=network_id,
            link_id=link_id,
            label=label,
            incident_type=incident_type,
            capacity_multiplier=float(capacity_multiplier),
            lat=lat,
            lng=lng,
            road_name=link.name or link.highway or link_id,
            created_at=datetime.now(timezone.utc).isoformat(),
        )
        with self._lock:
            self._incidents[record.id] = record
        return record

    def list_incidents(self, network_id: str | None = None) -> list[dict[str, Any]]:
        with self._lock:
            items = [
                rec.to_dict()
                for rec in self._incidents.values()
                if network_id is None or rec.network_id == network_id
            ]
        return items

    def delete_incident(self, incident_id: str) -> bool:
        with self._lock:
            return self._incidents.pop(incident_id, None) is not None

    def clear_incidents(self, network_id: str | None = None) -> int:
        with self._lock:
            if network_id is None:
                count = len(self._incidents)
                self._incidents.clear()
                return count
            to_remove = [k for k, v in self._incidents.items() if v.network_id == network_id]
            for key in to_remove:
                del self._incidents[key]
            return len(to_remove)

    def _link_volume_and_vc(
        self,
        link: LinkData,
        *,
        hour: float,
        demand_mult: float,
        state: NetworkState,
    ) -> tuple[float, float, float, float]:
        base_ratio = HIGHWAY_BASE_LOAD.get(link.highway or "tertiary", 0.55)
        jitter = _deterministic_jitter(link.id)
        load_factor = diurnal_load_factor(hour)
        volume = max(
            0.0,
            link.capacity * max(0.08, base_ratio + jitter) * load_factor * demand_mult,
        )

        inc_mult = state.incident_multiplier(link.id)
        cap_eff = effective_capacity(
            link,
            weather_factor=state.weather_factor,
            incident_multiplier=inc_mult,
        )
        vc = volume / cap_eff
        tt = bpr_travel_time(
            link,
            volume,
            weather_factor=state.weather_factor,
            incident_multiplier=inc_mult,
        )
        return volume, vc, tt, cap_eff

    def evaluate_point(self, lat: float, lng: float) -> dict[str, Any]:
        """Look up nearest Hyderabad link and return simulated BPR status for a route point."""
        index = self._get_hyd_index()
        link = index.nearest(lat, lng)
        if link is None:
            return {
                "link_id": None,
                "road_name": None,
                "vc_ratio": 0.45,
                "state": "free",
                "color": BAND_COLORS["free"],
                "delay_factor": 1.0,
                "has_incident": False,
            }

        with self._lock:
            hour = self.hour
            demand_mult = self.demand_multiplier
            state = NetworkState(
                weather_factor=self.weather_factor,
                incidents={
                    r.link_id: r.capacity_multiplier
                    for r in self._incidents.values()
                    if r.network_id == "hyderabad"
                },
            )

        _, vc, tt, _ = self._link_volume_and_vc(
            link, hour=hour, demand_mult=demand_mult, state=state
        )
        band = classify_vc(vc)
        delay_factor = (tt / link.free_flow_time_min) if link.free_flow_time_min > 0 else 1.0
        return {
            "link_id": link.id,
            "road_name": link.name or link.highway,
            "vc_ratio": round(vc, 3),
            "state": band,
            "color": BAND_COLORS[band],
            "delay_factor": round(delay_factor, 3),
            "has_incident": link.id in state.incidents,
        }

    def get_hyderabad_link_costs(self) -> dict[str, float]:
        """Current BPR congested travel times (min) on every Hyderabad link."""
        hyd = load_network("hyderabad")
        with self._lock:
            hour = self.hour
            demand_mult = self.demand_multiplier
            weather = self.weather_factor
            inc_map: dict[str, float] = {}
            for rec in self._incidents.values():
                if rec.network_id == "hyderabad":
                    inc_map[rec.link_id] = min(
                        inc_map.get(rec.link_id, 1.0), rec.capacity_multiplier
                    )
        state = NetworkState(weather_factor=weather, incidents=inc_map)
        costs: dict[str, float] = {}
        for link in hyd.links:
            if state.is_blocked(link.id):
                continue
            _, _, tt, _ = self._link_volume_and_vc(
                link, hour=hour, demand_mult=demand_mult, state=state
            )
            costs[link.id] = tt
        return costs

    def get_snapshot(
        self,
        *,
        network_id: str = "hyderabad",
        include_segments: bool = False,
        max_segments: int = 1200,
    ) -> dict[str, Any]:
        """Compute full simulated BPR snapshot (split, 24 h curve, worst corridors, segments)."""
        net = load_network(network_id)
        with self._lock:
            hour = self.hour
            weather = self.weather_factor
            demand_mult = self.demand_multiplier
            incidents_list = [
                r.to_dict() for r in self._incidents.values() if r.network_id == network_id
            ]
            inc_map: dict[str, float] = {}
            for rec in self._incidents.values():
                if rec.network_id == network_id:
                    inc_map[rec.link_id] = min(
                        inc_map.get(rec.link_id, 1.0), rec.capacity_multiplier
                    )

        state = NetworkState(weather_factor=weather, incidents=inc_map)
        counts = {"free": 0, "moderate": 0, "heavy": 0, "severe": 0}
        vc_sum = 0.0
        max_vc = 0.0
        corridor_buckets: dict[str, list[float]] = {}
        scored_segments: list[tuple[float, dict[str, Any]]] = []

        for link in net.links:
            vol, vc, tt, cap_eff = self._link_volume_and_vc(
                link, hour=hour, demand_mult=demand_mult, state=state
            )
            band = classify_vc(vc)
            counts[band] += 1
            vc_sum += vc
            if vc > max_vc:
                max_vc = vc

            corridor_name = link.name or f"{link.highway or 'road'} ({link.id})"
            if link.name or network_id == "sioux_falls":
                corridor_buckets.setdefault(corridor_name, []).append(vc)

            if include_segments and net.is_geographic and link.geometry:
                # Prioritize incidents, major arterials, and higher V/C when capping payload size.
                priority = vc + (5.0 if link.id in inc_map else 0.0)
                if link.highway in {"motorway", "trunk", "primary"}:
                    priority += 0.6
                elif link.highway == "secondary":
                    priority += 0.3
                scored_segments.append(
                    (
                        priority,
                        {
                            "link_id": link.id,
                            "road_name": link.name or link.highway,
                            "highway": link.highway,
                            "coordinates": link.geometry,
                            "vc_ratio": round(vc, 3),
                            "state": band,
                            "color": BAND_COLORS[band],
                            "volume": round(vol, 1),
                            "effective_capacity": round(cap_eff, 1),
                            "travel_time_min": round(tt, 3),
                            "has_incident": link.id in inc_map,
                        },
                    )
                )

        n_links = max(len(net.links), 1)
        mean_vc = vc_sum / n_links

        # Precompute unit-diurnal V/C sum so the 24-hour curve computes in O(M) not O(24*M).
        base_vc_sum = 0.0
        for link in net.links:
            base_ratio = HIGHWAY_BASE_LOAD.get(link.highway or "tertiary", 0.55)
            cap_h = effective_capacity(
                link,
                weather_factor=weather,
                incident_multiplier=state.incident_multiplier(link.id),
            )
            base_vc_sum += (
                link.capacity * max(0.08, base_ratio + _deterministic_jitter(link.id)) * demand_mult
            ) / cap_h
        unit_mean_vc = base_vc_sum / n_links

        # 24-hour congestion index curve (0..100 scaled directly from simulated mean V/C).
        trend_24h: list[dict[str, Any]] = []
        peak_hour = 0
        peak_index = -1.0
        for h in range(24):
            avg_vc_h = unit_mean_vc * diurnal_load_factor(float(h))
            idx_h = round(min(100.0, avg_vc_h * 100.0), 1)
            if idx_h > peak_index:
                peak_index = idx_h
                peak_hour = h
            trend_24h.append(
                {
                    "hour": h,
                    "label": f"{h:02d}:00",
                    "mean_vc": round(avg_vc_h, 3),
                    "congestion_index": idx_h,
                }
            )

        worst_corridors = []
        for road_name, vcs in corridor_buckets.items():
            peak_c = max(vcs)
            mean_c = sum(vcs) / len(vcs)
            worst_corridors.append(
                {
                    "road": road_name,
                    "state": classify_vc(peak_c),
                    "vc_max": round(peak_c, 2),
                    "vc_mean": round(mean_c, 2),
                    "segment_count": len(vcs),
                }
            )
        worst_corridors.sort(key=lambda r: (-r["vc_max"], -r["vc_mean"], r["road"]))

        segments_out: list[dict[str, Any]] = []
        if include_segments:
            scored_segments.sort(key=lambda item: -item[0])
            segments_out = [seg for _, seg in scored_segments[:max_segments]]

        return {
            "network_id": network_id,
            "coordinate_system": net.coordinate_system,
            "traffic_mode": "simulated_bpr",
            "data_source_label": "Simulated BPR model — not a live feed",
            "hour": hour,
            "weather_factor": weather,
            "demand_multiplier": demand_mult,
            "link_count": len(net.links),
            "mean_vc": round(mean_vc, 3),
            "max_vc": round(max_vc, 3),
            "congestion_index": round(min(100.0, mean_vc * 100.0), 1),
            "peak_hour": f"{peak_hour:02d}:00",
            "condition_split": [
                {
                    "state": band,
                    "count": counts[band],
                    "pct": round(counts[band] / n_links * 100.0, 1),
                    "color": BAND_COLORS[band],
                }
                for band in ("free", "moderate", "heavy", "severe")
            ],
            "trend_24h": trend_24h,
            "worst_corridors": worst_corridors[:12],
            "incidents": incidents_list,
            "segments": segments_out,
        }
