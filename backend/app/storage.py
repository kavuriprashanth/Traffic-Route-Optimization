"""Lightweight SQLite persistence for benchmark runs and route requests.

Uses Python's built-in ``sqlite3`` module so Phase 3 requires zero database
container or extra packages. PostgreSQL/PostGIS remains optional for Phase 5.
"""

from __future__ import annotations

import json
import sqlite3
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


class RunStore:
    """Thread-safe SQLite store for reproducible runs and analytics."""

    def __init__(self, db_path: Path) -> None:
        self.db_path = db_path
        self._lock = threading.Lock()
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path), timeout=10.0)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_schema(self) -> None:
        with self._lock, self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS benchmark_runs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    created_at TEXT NOT NULL,
                    network_id TEXT NOT NULL,
                    seed INTEGER NOT NULL,
                    repeats INTEGER NOT NULL,
                    fleet_size INTEGER NOT NULL,
                    demand_scale REAL NOT NULL,
                    k_paths INTEGER NOT NULL,
                    solvers_json TEXT NOT NULL,
                    bound_tstt REAL NOT NULL,
                    payload_json TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS route_requests (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    created_at TEXT NOT NULL,
                    origin_label TEXT,
                    destination_label TEXT,
                    origin_lat REAL NOT NULL,
                    origin_lng REAL NOT NULL,
                    dest_lat REAL NOT NULL,
                    dest_lng REAL NOT NULL,
                    mode TEXT NOT NULL,
                    provider TEXT NOT NULL,
                    distance_km REAL NOT NULL,
                    duration_min REAL NOT NULL,
                    delay_min REAL NOT NULL,
                    co2_kg REAL NOT NULL,
                    mean_vc REAL NOT NULL,
                    max_vc REAL NOT NULL,
                    hour REAL NOT NULL
                );

                CREATE TABLE IF NOT EXISTS traffic_observations (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    recorded_at TEXT NOT NULL,
                    avg_speed_kmh REAL NOT NULL,
                    free_flow_speed_kmh REAL NOT NULL,
                    congestion_index REAL NOT NULL,
                    observed_segments INTEGER NOT NULL,
                    live_incident_count INTEGER NOT NULL,
                    provider TEXT NOT NULL
                );
                """
            )

    def save_traffic_observation(
        self,
        *,
        recorded_at: str,
        avg_speed_kmh: float,
        free_flow_speed_kmh: float,
        congestion_index: float,
        observed_segments: int,
        live_incident_count: int,
        provider: str = "tomtom",
    ) -> int:
        with self._lock, self._connect() as conn:
            cur = conn.execute(
                """
                INSERT INTO traffic_observations (
                    recorded_at, avg_speed_kmh, free_flow_speed_kmh,
                    congestion_index, observed_segments, live_incident_count, provider
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    recorded_at,
                    float(avg_speed_kmh),
                    float(free_flow_speed_kmh),
                    float(congestion_index),
                    int(observed_segments),
                    int(live_incident_count),
                    provider,
                ),
            )
            return int(cur.lastrowid)

    def list_traffic_observations(self, limit: int = 48) -> list[dict[str, Any]]:
        with self._lock, self._connect() as conn:
            rows = conn.execute(
                """
                SELECT recorded_at, avg_speed_kmh, free_flow_speed_kmh,
                       congestion_index, observed_segments, live_incident_count, provider
                FROM traffic_observations
                ORDER BY id DESC
                LIMIT ?
                """,
                (limit,),
            ).fetchall()
        return [dict(r) for r in reversed(rows)]

    def save_benchmark_run(self, payload: dict[str, Any]) -> int:
        now = datetime.now(timezone.utc).isoformat()
        with self._lock, self._connect() as conn:
            cur = conn.execute(
                """
                INSERT INTO benchmark_runs (
                    created_at, network_id, seed, repeats, fleet_size,
                    demand_scale, k_paths, solvers_json, bound_tstt, payload_json
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    now,
                    str(payload["network_id"]),
                    int(payload["seed"]),
                    int(payload["repeats"]),
                    int(payload["fleet_size"]),
                    float(payload["demand_scale"]),
                    int(payload["k_paths"]),
                    json.dumps(payload["solvers"]),
                    float(payload["reference_bound"]["so_lower_bound_tstt"]),
                    json.dumps(payload),
                ),
            )
            return int(cur.lastrowid)

    def save_route_request(
        self,
        *,
        origin_label: str | None,
        destination_label: str | None,
        origin_lat: float,
        origin_lng: float,
        dest_lat: float,
        dest_lng: float,
        mode: str,
        provider: str,
        distance_km: float,
        duration_min: float,
        delay_min: float,
        co2_kg: float,
        mean_vc: float,
        max_vc: float,
        hour: float,
    ) -> int:
        now = datetime.now(timezone.utc).isoformat()
        with self._lock, self._connect() as conn:
            cur = conn.execute(
                """
                INSERT INTO route_requests (
                    created_at, origin_label, destination_label,
                    origin_lat, origin_lng, dest_lat, dest_lng,
                    mode, provider, distance_km, duration_min,
                    delay_min, co2_kg, mean_vc, max_vc, hour
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    now,
                    origin_label,
                    destination_label,
                    float(origin_lat),
                    float(origin_lng),
                    float(dest_lat),
                    float(dest_lng),
                    mode,
                    provider,
                    float(distance_km),
                    float(duration_min),
                    float(delay_min),
                    float(co2_kg),
                    float(mean_vc),
                    float(max_vc),
                    float(hour),
                ),
            )
            return int(cur.lastrowid)

    def list_benchmark_runs(self, limit: int = 25) -> list[dict[str, Any]]:
        with self._lock, self._connect() as conn:
            rows = conn.execute(
                """
                SELECT id, created_at, network_id, seed, repeats, fleet_size,
                       demand_scale, k_paths, solvers_json, bound_tstt
                FROM benchmark_runs
                ORDER BY id DESC
                LIMIT ?
                """,
                (limit,),
            ).fetchall()
        return [
            {
                "id": int(r["id"]),
                "created_at": r["created_at"],
                "network_id": r["network_id"],
                "seed": int(r["seed"]),
                "repeats": int(r["repeats"]),
                "fleet_size": int(r["fleet_size"]),
                "demand_scale": float(r["demand_scale"]),
                "k_paths": int(r["k_paths"]),
                "solvers": json.loads(r["solvers_json"]),
                "bound_tstt": float(r["bound_tstt"]),
            }
            for r in rows
        ]

    def get_benchmark_run(self, run_id: int) -> dict[str, Any] | None:
        with self._lock, self._connect() as conn:
            row = conn.execute(
                "SELECT id, created_at, payload_json FROM benchmark_runs WHERE id = ?",
                (run_id,),
            ).fetchone()
        if row is None:
            return None
        payload = json.loads(row["payload_json"])
        payload["id"] = int(row["id"])
        payload["created_at"] = row["created_at"]
        return payload

    def list_route_requests(self, limit: int = 25) -> list[dict[str, Any]]:
        with self._lock, self._connect() as conn:
            rows = conn.execute(
                """
                SELECT * FROM route_requests
                ORDER BY id DESC
                LIMIT ?
                """,
                (limit,),
            ).fetchall()
        return [dict(r) for r in rows]

    def analytics_summary(self) -> dict[str, Any]:
        with self._lock, self._connect() as conn:
            bench_rows = conn.execute("SELECT payload_json FROM benchmark_runs").fetchall()
            route_rows = conn.execute("SELECT * FROM route_requests").fetchall()

        solver_gaps: dict[str, list[float]] = {}
        solver_runtimes: dict[str, list[float]] = {}
        for row in bench_rows:
            payload = json.loads(row["payload_json"])
            for entry in payload.get("leaderboard", []):
                algo = entry["algorithm"]
                solver_gaps.setdefault(algo, []).append(float(entry["gap_mean_pct"]))
                solver_runtimes.setdefault(algo, []).append(float(entry["runtime_mean_ms"]))

        solver_summary = [
            {
                "algorithm": algo,
                "runs": len(vals),
                "mean_gap_to_bound_pct": round(sum(vals) / len(vals), 3),
                "mean_runtime_ms": round(
                    sum(solver_runtimes[algo]) / len(solver_runtimes[algo]), 2
                ),
            }
            for algo, vals in sorted(solver_gaps.items())
        ]

        hourly_counts = [0] * 24
        provider_counts: dict[str, int] = {}
        total_dist = 0.0
        total_delay = 0.0
        total_co2 = 0.0
        for r in route_rows:
            hr = max(0, min(23, int(float(r["hour"]))))
            hourly_counts[hr] += 1
            prov = str(r["provider"])
            provider_counts[prov] = provider_counts.get(prov, 0) + 1
            total_dist += float(r["distance_km"])
            total_delay += float(r["delay_min"])
            total_co2 += float(r["co2_kg"])

        return {
            "total_benchmark_runs": len(bench_rows),
            "total_route_requests": len(route_rows),
            "solver_summary": solver_summary,
            "route_totals": {
                "distance_km": round(total_dist, 2),
                "delay_min": round(total_delay, 2),
                "co2_kg": round(total_co2, 2),
                "avg_delay_min": round(total_delay / len(route_rows), 2) if route_rows else 0.0,
            },
            "requests_by_hour": [
                {"hour": h, "count": hourly_counts[h]} for h in range(24)
            ],
            "provider_breakdown": provider_counts,
            "formulas": {
                "bpr_travel_time": "t(v) = t0 * (1 + b * (v / C_eff)^power)",
                "gap_to_bound_pct": "((TSTT_solver - LB_FW_SO) / LB_FW_SO) * 100",
                "co2_kg": "distance_km * 0.12 kg/veh-km (illustrative passenger car factor)",
                "ci_95": "t_{0.975, n-1} * (sample_std / sqrt(n)) across repeat seeds",
            },
        }
