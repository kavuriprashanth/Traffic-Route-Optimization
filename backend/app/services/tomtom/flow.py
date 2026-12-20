"""TomTom Traffic Flow API service for Hyderabad corridors.

Retrieves real observed currentSpeed / freeFlowSpeed values and derives an
explicitly labelled **ESTIMATED** V/C ratio by inverting BPR (since TomTom
does not supply raw vehicle volume counts).
"""

from __future__ import annotations

import math
from typing import Any

from app.services.tomtom.cache import TTLCache
from app.services.tomtom.client import TomTomClient, TomTomError
from graph.bpr import classify_vc

BAND_COLORS: dict[str, str] = {
    "free": "#16A34A",
    "moderate": "#D97706",
    "heavy": "#EA580C",
    "severe": "#DC2626",
}

# Curated major Hyderabad corridor probe points (kept compact to conserve free-tier quota).
HYDERABAD_FLOW_PROBES: list[dict[str, Any]] = [
    {"id": "orr_gachibowli", "name": "Gachibowli / ORR", "lat": 17.4401, "lng": 78.3489},
    {"id": "hitec_city", "name": "HITEC City Corridor", "lat": 17.4504, "lng": 78.3808},
    {"id": "jubilee_hills", "name": "Jubilee Hills Rd 36", "lat": 17.4319, "lng": 78.4073},
    {"id": "banjara_hills", "name": "Banjara Hills Rd 12", "lat": 17.4156, "lng": 78.4350},
    {"id": "panjagutta", "name": "Panjagutta / NH 65", "lat": 17.4256, "lng": 78.4513},
    {"id": "begumpet", "name": "Begumpet Flyover", "lat": 17.4441, "lng": 78.4682},
    {"id": "secunderabad", "name": "Secunderabad Junction", "lat": 17.4399, "lng": 78.4983},
    {"id": "mehdipatnam", "name": "Mehdipatnam / PVNR", "lat": 17.3916, "lng": 78.4418},
    {"id": "charminar", "name": "Old City / Charminar", "lat": 17.3616, "lng": 78.4747},
    {"id": "kukatpally", "name": "Kukatpally Y-Junction", "lat": 17.4875, "lng": 78.4089},
]

# Default BPR parameters used only to invert speed delay into an ESTIMATED V/C ratio.
_INV_B = 0.15
_INV_POWER = 4.0


def estimate_vc_from_speeds(current_speed_kmh: float, free_flow_speed_kmh: float) -> float | None:
    """Invert BPR t/t0 = 1 + b*(V/C)^p from observed speed ratio.

    Returns an **ESTIMATED** V/C indicator — NOT measured vehicle volume/capacity.
    """
    if current_speed_kmh <= 0.0 or free_flow_speed_kmh <= 0.0:
        return None
    if current_speed_kmh >= free_flow_speed_kmh:
        return 0.0
    delay_ratio = (free_flow_speed_kmh / current_speed_kmh) - 1.0
    return round(math.pow(max(0.0, delay_ratio) / _INV_B, 1.0 / _INV_POWER), 3)


def _downsample_coords(raw_coords: list[dict[str, Any]], max_points: int = 42) -> list[list[float]]:
    if not raw_coords:
        return []
    step = max(1, math.ceil(len(raw_coords) / max_points))
    pts = [
        [round(float(c["latitude"]), 5), round(float(c["longitude"]), 5)]
        for c in raw_coords[::step]
        if "latitude" in c and "longitude" in c
    ]
    last = raw_coords[-1]
    if "latitude" in last and "longitude" in last:
        last_pt = [round(float(last["latitude"]), 5), round(float(last["longitude"]), 5)]
        if not pts or pts[-1] != last_pt:
            pts.append(last_pt)
    return pts


def _band_from_speed_ratio(ratio: float, road_closure: bool) -> str:
    if road_closure or ratio < 0.45:
        return "severe"
    if ratio < 0.65:
        return "heavy"
    if ratio < 0.85:
        return "moderate"
    return "free"


class TomTomFlowService:
    def __init__(self, client: TomTomClient, ttl_seconds: int = 60) -> None:
        self.client = client
        self.cache: TTLCache[dict[str, Any]] = TTLCache(ttl_seconds=ttl_seconds)

    def fetch_corridors(self, *, force_refresh: bool = False) -> dict[str, Any]:
        """Fetch live flow speeds across Hyderabad probe corridors with TTL cache."""
        cache_key = "hyderabad_flow_all"
        if not force_refresh:
            fresh = self.cache.get_fresh(cache_key)
            if fresh is not None:
                return {
                    **fresh.value,
                    "cached": True,
                    "stale": False,
                    "updated_at": fresh.fetched_at_utc,
                }

        if not self.client.is_configured:
            return {
                "status": "not_configured",
                "message": "TOMTOM_API_KEY is not configured on the backend.",
                "segments": [],
                "cached": False,
                "stale": False,
                "updated_at": None,
                "source": "UNAVAILABLE",
            }

        segments: list[dict[str, Any]] = []
        errors: list[str] = []
        auth_failed: str | None = None
        rate_limited: str | None = None

        for probe in HYDERABAD_FLOW_PROBES:
            try:
                data = self.client.get_json(
                    "traffic/services/4/flowSegmentData/absolute/10/json",
                    {"point": f"{probe['lat']},{probe['lng']}", "unit": "KMPH"},
                )
                fs = data.get("flowSegmentData") or {}
                cur_spd = float(fs.get("currentSpeed", 0.0))
                ff_spd = float(fs.get("freeFlowSpeed", 0.0))
                cur_tt = float(fs.get("currentTravelTime", 0.0))
                ff_tt = float(fs.get("freeFlowTravelTime", 0.0))
                confidence = fs.get("confidence")
                closure = bool(fs.get("roadClosure", False))
                raw_coords = (fs.get("coordinates") or {}).get("coordinate") or []
                coords = _downsample_coords(raw_coords)
                if cur_spd <= 0.0 and ff_spd <= 0.0:
                    continue

                ratio = (cur_spd / ff_spd) if ff_spd > 0.0 else 0.0
                congestion_pct = round(max(0.0, (1.0 - ratio) * 100.0), 1)
                band = _band_from_speed_ratio(ratio, closure)
                est_vc = estimate_vc_from_speeds(cur_spd, ff_spd)
                delay_s = max(0.0, cur_tt - ff_tt)

                segments.append(
                    {
                        "id": probe["id"],
                        "name": probe["name"],
                        "frc": fs.get("frc"),
                        "lat": probe["lat"],
                        "lng": probe["lng"],
                        "current_speed_kmh": round(cur_spd, 1),
                        "free_flow_speed_kmh": round(ff_spd, 1),
                        "speed_ratio": round(ratio, 3),
                        "current_travel_time_s": round(cur_tt, 1),
                        "free_flow_travel_time_s": round(ff_tt, 1),
                        "delay_s": round(delay_s, 1),
                        "congestion_pct": congestion_pct,
                        "estimated_vc": est_vc,
                        "vc_band": classify_vc(est_vc) if est_vc is not None else band,
                        "state": band,
                        "color": BAND_COLORS[band],
                        "confidence": (
                            round(float(confidence), 2) if confidence is not None else None
                        ),
                        "road_closure": closure,
                        "coordinates": coords,
                        "speed_source": "LIVE",
                        "vc_source": "ESTIMATED",
                        "volume_source": "UNAVAILABLE",
                    }
                )
            except TomTomError as exc:
                if exc.status_code == "auth_error":
                    auth_failed = str(exc)
                    break
                if exc.status_code == "rate_limited":
                    rate_limited = str(exc)
                    break
                errors.append(f"{probe['id']}: {exc}")

        if segments:
            result = {
                "status": "live" if not (errors or rate_limited) else "partial",
                "message": (
                    rate_limited
                    if rate_limited
                    else (f"{len(errors)} corridor probe(s) failed." if errors else None)
                ),
                "segments": segments,
                "probe_count": len(HYDERABAD_FLOW_PROBES),
                "observed_count": len(segments),
                "source": "LIVE",
            }
            entry = self.cache.set(cache_key, result)
            return {**result, "cached": False, "stale": False, "updated_at": entry.fetched_at_utc}

        # Fall back honestly to stale cache if available.
        stale_entry, _ = self.cache.get_any(cache_key)
        status = (
            "auth_error"
            if auth_failed
            else ("rate_limited" if rate_limited else "unavailable")
        )
        msg = auth_failed or rate_limited or (errors[0] if errors else "No flow data returned.")
        if stale_entry is not None:
            return {
                **stale_entry.value,
                "status": "stale",
                "message": f"{msg} Showing cached observations from {stale_entry.fetched_at_utc}.",
                "cached": True,
                "stale": True,
                "updated_at": stale_entry.fetched_at_utc,
            }

        return {
            "status": status,
            "message": msg,
            "segments": [],
            "probe_count": len(HYDERABAD_FLOW_PROBES),
            "observed_count": 0,
            "cached": False,
            "stale": False,
            "updated_at": None,
            "source": "UNAVAILABLE",
        }
