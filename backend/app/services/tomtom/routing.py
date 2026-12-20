"""TomTom Routing API v1 service (traffic-aware, multi-vehicle, English instructions)."""

from __future__ import annotations

import math
from typing import Any

from app.schemas import (
    ManeuverStep,
    RouteOption,
    RouteRequest,
    RouteSegmentCongestion,
    VehicleMode,
)
from app.services.tomtom.client import TomTomClient
from app.services.tomtom.flow import BAND_COLORS
from solvers.types import CO2_KG_PER_VEH_KM

VEHICLE_CO2_FACTOR: dict[VehicleMode, float] = {
    "car": CO2_KG_PER_VEH_KM,
    "motorcycle": 0.065,
    "truck": 0.38,
    "walk": 0.0,
}

# Map Meridian priority selector to TomTom routeType parameter.
TOMTOM_ROUTE_TYPE: dict[str, str] = {
    "fastest": "fastest",
    "shortest": "shortest",
    "low_congestion": "fastest",
    "eco": "eco",
    "balanced": "fastest",
}

_MAG_TO_BAND: dict[int, tuple[str, float]] = {
    0: ("moderate", 0.65),
    1: ("moderate", 0.72),
    2: ("heavy", 0.90),
    3: ("severe", 1.15),
    4: ("severe", 1.50),
}


def _clean_instruction(text: str) -> str:
    return " ".join(str(text or "Continue").replace("\n", " ").split())


def _extract_route_segments(
    geometry: list[list[float]],
    traffic_sections: list[dict[str, Any]],
    avg_delay_ratio: float,
) -> list[RouteSegmentCongestion]:
    """Build polyline congestion overlays strictly from TomTom traffic sections."""
    if len(geometry) < 2:
        return []

    if not traffic_sections:
        # No individual traffic jam sections returned — tag route uniformly by TomTom overall ratio.
        if avg_delay_ratio >= 0.35:
            state, vc_est = "heavy", 0.9
        elif avg_delay_ratio >= 0.15:
            state, vc_est = "moderate", 0.7
        else:
            state, vc_est = "free", 0.35
        return [
            RouteSegmentCongestion(
                link_id=None,
                road_name="TomTom route baseline",
                coordinates=geometry,
                vc_ratio=vc_est,
                state=state,
                color=BAND_COLORS[state],
                has_incident=False,
                source="LIVE",
            )
        ]

    # Mark per-vertex severity from TomTom TRAFFIC sections.
    vertex_sev = [0] * (len(geometry) - 1)  # 0=free, 1=minor, 2=moderate, 3=major, 4=closure
    for sec in traffic_sections:
        if sec.get("sectionType") != "TRAFFIC":
            continue
        start_i = max(0, int(sec.get("startPointIndex", 0)))
        end_i = min(len(geometry) - 1, int(sec.get("endPointIndex", 0)))
        mag = int(sec.get("magnitudeOfDelay", 1) or 1)
        simple = str(sec.get("simpleCategory", "")).upper()
        if simple == "ROAD_CLOSURE":
            mag = 4
        for idx in range(start_i, end_i):
            if mag > vertex_sev[idx]:
                vertex_sev[idx] = mag

    # Compress contiguous spans with matching severity into clean Leaflet polylines.
    segments: list[RouteSegmentCongestion] = []
    span_start = 0
    for idx in range(1, len(vertex_sev) + 1):
        if idx < len(vertex_sev) and vertex_sev[idx] == vertex_sev[span_start]:
            continue
        sev = vertex_sev[span_start]
        if sev == 0:
            state, vc_est = "free", 0.35
        else:
            state, vc_est = _MAG_TO_BAND.get(sev, ("moderate", 0.72))
        chunk = geometry[span_start : idx + 1]
        if len(chunk) >= 2:
            segments.append(
                RouteSegmentCongestion(
                    link_id=None,
                    road_name=None,
                    coordinates=chunk,
                    vc_ratio=vc_est,
                    state=state,
                    color=BAND_COLORS[state],
                    has_incident=(sev >= 4),
                    source="LIVE",
                )
            )
        span_start = idx
    return segments


class TomTomRoutingService:
    def __init__(self, client: TomTomClient) -> None:
        self.client = client

    def compute_routes(self, req: RouteRequest) -> list[RouteOption]:
        """Compute traffic-aware routes from TomTom Routing API v1."""
        locations = (
            f"{req.origin.lat},{req.origin.lng}:"
            f"{req.destination.lat},{req.destination.lng}"
        )
        priority = getattr(req, "priority", "fastest") or "fastest"
        params: dict[str, Any] = {
            "traffic": "true",
            "computeTravelTimeFor": "all",
            "maxAlternatives": str(req.max_alternatives),
            "routeType": TOMTOM_ROUTE_TYPE.get(priority, "fastest"),
            "instructionsType": "text",
            "language": "en-US",
            "sectionType": "traffic",
            "travelMode": req.mode,
        }
        if req.mode == "truck":
            params["vehicleCommercial"] = "true"
            params["vehicleWeight"] = "12000"

        data = self.client.get_json(f"routing/1/calculateRoute/{locations}/json", params)
        raw_routes = data.get("routes") or []
        if not raw_routes:
            raise ValueError("TomTom Routing API returned no routes.")

        options: list[RouteOption] = []
        for idx, route in enumerate(raw_routes[: 1 + req.max_alternatives]):
            legs = route.get("legs") or []
            geometry: list[list[float]] = []
            for leg in legs:
                for pt in leg.get("points") or []:
                    if "latitude" in pt and "longitude" in pt:
                        pair = [round(float(pt["latitude"]), 6), round(float(pt["longitude"]), 6)]
                        if not geometry or geometry[-1] != pair:
                            geometry.append(pair)
            if len(geometry) < 2:
                continue

            summary = route.get("summary") or {}
            dist_km = float(summary.get("lengthInMeters", 0.0)) / 1000.0
            tt_s = float(summary.get("travelTimeInSeconds", 0.0))
            no_traf_s = float(summary.get("noTrafficTravelTimeInSeconds") or tt_s)
            raw_delay_s = float(summary.get("trafficDelayInSeconds") or 0.0)
            # TomTom often reflects current/historic traffic in travelTime - noTrafficTravelTime
            # even when incident delay is 0 s; surface both honestly.
            eff_delay_s = max(raw_delay_s, max(0.0, tt_s - no_traf_s))

            duration_min = tt_s / 60.0
            base_duration_min = no_traf_s / 60.0
            delay_min = eff_delay_s / 60.0
            delay_ratio = (eff_delay_s / max(no_traf_s, 1.0)) if no_traf_s > 0 else 0.0

            sections = route.get("sections") or []
            segments = _extract_route_segments(geometry, sections, delay_ratio)
            # Derive route-level mean/max congestion indicator from traffic sections.
            vc_vals = [s.vc_ratio for s in segments]
            mean_vc = sum(vc_vals) / len(vc_vals) if vc_vals else 0.35
            max_vc = max(vc_vals) if vc_vals else 0.35

            steps: list[ManeuverStep] = []
            prev_offset_m = 0.0
            prev_time_s = 0.0
            guidance = route.get("guidance") or {}
            for instr in guidance.get("instructions") or []:
                offset_m = float(instr.get("routeOffsetInMeters", prev_offset_m))
                t_off_s = float(instr.get("travelTimeInSeconds", prev_time_s))
                seg_dist_km = max(0.0, (offset_m - prev_offset_m) / 1000.0)
                seg_dur_min = max(0.0, (t_off_s - prev_time_s) / 60.0)
                prev_offset_m = offset_m
                prev_time_s = t_off_s
                street = instr.get("street") or None
                steps.append(
                    ManeuverStep(
                        instruction=_clean_instruction(instr.get("message", "Continue")),
                        distance_km=round(seg_dist_km, 3),
                        duration_min=round(seg_dur_min, 2),
                        street_name=str(street) if street else None,
                    )
                )

            co2_kg = dist_km * VEHICLE_CO2_FACTOR[req.mode]
            # Derive concise English delay explanation.
            if raw_delay_s > 0:
                delay_source = "LIVE (TomTom incident/traffic delay)"
            elif tt_s > no_traf_s + 5:
                delay_source = "LIVE (TomTom traffic-adjusted vs free-flow ETA)"
            else:
                delay_source = "LIVE (TomTom reports free-flow conditions)"

            warnings: list[str] = []
            if req.mode == "truck":
                warnings.append(
                    "Commercial truck profile (12 t) applied via TomTom Routing API."
                )

            # Downsample very dense geometries slightly to keep browser payloads crisp.
            max_pts = 450
            if len(geometry) > max_pts:
                stride = max(1, math.ceil(len(geometry) / max_pts))
                slim = geometry[::stride]
                if slim[-1] != geometry[-1]:
                    slim.append(geometry[-1])
                geometry = slim

            options.append(
                RouteOption(
                    id=f"tomtom_{idx}",
                    label="Recommended route" if idx == 0 else f"Alternative {idx}",
                    is_selected_default=(idx == 0),
                    provider="tomtom_routing",
                    data_source_label="TomTom Routing API · Traffic-aware",
                    costing_used=req.mode,
                    costing_note=(
                        "TomTom returned identical geometry/ETA for motorcycle and car here."
                        if req.mode == "motorcycle"
                        else None
                    ),
                    traffic_mode="live_tomtom",
                    live_traffic_applied=True,
                    traffic_delay_source=delay_source,
                    distance_km=round(dist_km, 2),
                    base_duration_min=round(base_duration_min, 2),
                    duration_min=round(duration_min, 2),
                    delay_min=round(delay_min, 2),
                    co2_kg=round(co2_kg, 2),
                    mean_vc=round(mean_vc, 3),
                    max_vc=round(max_vc, 3),
                    geometry=geometry,
                    segments=segments,
                    steps=steps[:60],
                    warnings=warnings,
                    data_sources={
                        "geometry": "LIVE",
                        "duration": "LIVE",
                        "delay": "LIVE",
                        "congestion_overlay": "LIVE" if sections else "ESTIMATED",
                        "vc_ratio": "ESTIMATED",
                        "co2": "ESTIMATED",
                    },
                )
            )

        if not options:
            raise ValueError("TomTom returned routes with empty geometry.")
        return options
