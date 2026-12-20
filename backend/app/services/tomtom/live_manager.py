"""Aggregator combining TomTom live observations, modelled BPR state, and SQLite trends."""

from __future__ import annotations

import threading
import time
from typing import Any

from app.config import Settings
from app.services.tomtom.client import TomTomClient
from app.services.tomtom.flow import TomTomFlowService
from app.services.tomtom.incidents import TomTomIncidentsService
from app.services.traffic_state import TrafficStateManager
from app.storage import RunStore


class LiveTrafficManager:
    """Coordinates cached TomTom flow/incidents polling and honest source tagging."""

    def __init__(
        self,
        settings: Settings,
        client: TomTomClient,
        traffic_manager: TrafficStateManager,
        run_store: RunStore,
    ) -> None:
        self.settings = settings
        self.client = client
        self.traffic_manager = traffic_manager
        self.run_store = run_store
        self.flow = TomTomFlowService(client, ttl_seconds=settings.traffic_refresh_seconds)
        self.incidents = TomTomIncidentsService(
            client, ttl_seconds=settings.traffic_refresh_seconds
        )
        self._lock = threading.Lock()
        self._last_manual_refresh = 0.0
        self._manual_cooldown_s = 5.0
        self._last_recorded_utc: str | None = None

    def get_live_snapshot(self, *, force_refresh: bool = False) -> dict[str, Any]:
        if force_refresh:
            with self._lock:
                elapsed = time.monotonic() - self._last_manual_refresh
                if elapsed < self._manual_cooldown_s:
                    force_refresh = False
                else:
                    self._last_manual_refresh = time.monotonic()

        flow_res = self.flow.fetch_corridors(force_refresh=force_refresh)
        inc_res = self.incidents.fetch_incidents(force_refresh=force_refresh)
        modelled_incidents = self.traffic_manager.list_incidents("hyderabad")
        bpr_snap = self.traffic_manager.get_snapshot(network_id="hyderabad", include_segments=False)

        flow_segs = flow_res.get("segments") or []
        avg_spd = (
            round(sum(s["current_speed_kmh"] for s in flow_segs) / len(flow_segs), 1)
            if flow_segs
            else None
        )
        avg_ff = (
            round(sum(s["free_flow_speed_kmh"] for s in flow_segs) / len(flow_segs), 1)
            if flow_segs
            else None
        )
        cong_idx = (
            round(sum(s["congestion_pct"] for s in flow_segs) / len(flow_segs), 1)
            if flow_segs
            else None
        )
        est_vc_vals = [s["estimated_vc"] for s in flow_segs if s.get("estimated_vc") is not None]
        mean_est_vc = (
            round(sum(est_vc_vals) / len(est_vc_vals), 3) if est_vc_vals else None
        )

        # Determine overall provider connection status honestly.
        statuses = {flow_res.get("status"), inc_res.get("status")}
        if "live" in statuses:
            both_live = flow_res.get("status") == "live" and inc_res.get("status") == "live"
            connection = "live" if both_live else "partial"
        elif "partial" in statuses:
            connection = "partial"
        elif "stale" in statuses:
            connection = "stale"
        elif "not_configured" in statuses:
            connection = "not_configured"
        elif "auth_error" in statuses:
            connection = "auth_error"
        elif "rate_limited" in statuses:
            connection = "rate_limited"
        else:
            connection = "unavailable"

        is_stale = bool(flow_res.get("stale") or inc_res.get("stale"))
        updated_at = flow_res.get("updated_at") or inc_res.get("updated_at")

        # Persist a real trend observation whenever a fresh live snapshot arrives.
        if (
            connection in {"live", "partial"}
            and not is_stale
            and not (flow_res.get("cached") and inc_res.get("cached"))
            and updated_at
            and updated_at != self._last_recorded_utc
            and avg_spd is not None
        ):
            self._last_recorded_utc = updated_at
            self.run_store.save_traffic_observation(
                recorded_at=updated_at,
                avg_speed_kmh=avg_spd,
                free_flow_speed_kmh=avg_ff or avg_spd,
                congestion_index=cong_idx or 0.0,
                observed_segments=len(flow_segs),
                live_incident_count=int(inc_res.get("total_provider_count", 0)),
                provider="tomtom",
            )

        messages = [m for m in (flow_res.get("message"), inc_res.get("message")) if m]
        return {
            "provider": "tomtom" if self.client.is_configured else "none",
            "connection_state": connection,
            "stale": is_stale,
            "cached": bool(flow_res.get("cached") and inc_res.get("cached")),
            "message": " · ".join(dict.fromkeys(messages)) if messages else None,
            "refresh_seconds": self.settings.traffic_refresh_seconds,
            "last_updated_utc": updated_at,
            "attribution": "Traffic data © TomTom · Map © OpenStreetMap contributors",
            "kpis": {
                "avg_observed_speed_kmh": avg_spd,
                "avg_free_flow_speed_kmh": avg_ff,
                "congestion_index": cong_idx,
                "mean_estimated_vc": mean_est_vc,
                "observed_segments": len(flow_segs),
                "total_probes": flow_res.get("probe_count", 0),
                "live_incident_count": int(inc_res.get("total_provider_count", 0)),
                "modelled_incident_count": len(modelled_incidents),
                "traffic_volume": None,
                "modelled_bpr_mean_vc": bpr_snap["mean_vc"],
                "modelled_bpr_congestion_index": bpr_snap["congestion_index"],
            },
            "sources": {
                "avg_observed_speed_kmh": "LIVE" if avg_spd is not None else "UNAVAILABLE",
                "avg_free_flow_speed_kmh": "LIVE" if avg_ff is not None else "UNAVAILABLE",
                "observed_segments": "LIVE" if flow_segs else "UNAVAILABLE",
                "congestion_index": "ESTIMATED" if cong_idx is not None else "UNAVAILABLE",
                "mean_estimated_vc": "ESTIMATED" if mean_est_vc is not None else "UNAVAILABLE",
                "live_incident_count": "LIVE" if inc_res.get("source") == "LIVE" else "UNAVAILABLE",
                "modelled_incident_count": "MODELLED",
                "traffic_volume": "UNAVAILABLE",
                "modelled_bpr_mean_vc": "MODELLED",
            },
            "formulas": {
                "congestion_index": "mean(max(0, 1 - currentSpeed / freeFlowSpeed)) * 100",
                "estimated_vc": (
                    "((max(0, freeFlowSpeed / currentSpeed - 1)) / 0.15) ^ (1 / 4) [inverted BPR]"
                ),
            },
            "flow_segments": flow_segs,
            "live_incidents": inc_res.get("incidents") or [],
            "modelled_incidents": modelled_incidents,
            "trend_history": self.run_store.list_traffic_observations(limit=48),
        }

    def get_status(self) -> dict[str, Any]:
        snap = self.get_live_snapshot(force_refresh=False)
        return {
            "tomtom_configured": self.client.is_configured,
            "connection_state": snap["connection_state"],
            "stale": snap["stale"],
            "refresh_seconds": snap["refresh_seconds"],
            "last_updated_utc": snap["last_updated_utc"],
            "message": snap["message"],
            "observed_segments": snap["kpis"]["observed_segments"],
            "live_incident_count": snap["kpis"]["live_incident_count"],
        }
