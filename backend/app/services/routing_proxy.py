"""Backend routing geometry proxy with server-side API keys and BPR enrichment.

Provider priority order:
1. Self-hosted Valhalla (``VALHALLA_URL``)
2. Stadia Maps Valhalla (``STADIA_API_KEY`` — kept strictly on backend)
3. OSRM fallback (``OSRM_URL``)
4. Local Hyderabad OSMnx graph fallback (offline/demo resilient)

Every returned route is enriched with segment-level simulated BPR congestion
computed on Meridian's shared Hyderabad road graph.
"""

from __future__ import annotations

import math
from typing import Any

import httpx

from app.config import Settings
from app.schemas import (
    ManeuverStep,
    RouteOption,
    RouteRequest,
    RouteResponse,
    RouteSegmentCongestion,
    VehicleMode,
)
from app.services.route_optimizer import rank_and_explain_routes
from app.services.tomtom.client import TomTomClient, TomTomError
from app.services.tomtom.routing import TomTomRoutingService
from app.services.traffic_state import TrafficStateManager
from graph.loader import load_network
from solvers.shortest_path import dijkstra_shortest_path
from solvers.types import CO2_KG_PER_VEH_KM

VALHALLA_COSTING: dict[VehicleMode, str] = {
    "car": "auto",
    "motorcycle": "motorcycle",
    "truck": "truck",
    "walk": "pedestrian",
}

VEHICLE_CO2_FACTOR: dict[VehicleMode, float] = {
    "car": CO2_KG_PER_VEH_KM,
    "motorcycle": 0.065,
    "truck": 0.38,
    "walk": 0.0,
}

PROVIDER_LABELS: dict[str, str] = {
    "tomtom_routing": "TomTom Routing API (live traffic)",
    "valhalla_self_hosted": "Valhalla (self-hosted)",
    "stadia_valhalla": "Stadia Maps Valhalla (server proxy)",
    "osrm_public": "OSRM fallback",
    "hyderabad_osmnx_graph": "Local Hyderabad OSMnx graph (offline fallback)",
}


class RoutingUnavailableError(RuntimeError):
    """Raised when no configured provider can safely route the requested mode."""


def decode_polyline(encoded: str, precision: int = 6) -> list[list[float]]:
    """Decode Google/Valhalla encoded polyline into ``[[lat, lng], ...]``."""
    factor = 10**precision
    coords: list[list[float]] = []
    idx = 0
    lat = 0
    lng = 0
    length = len(encoded)

    while idx < length:
        for is_lng in (False, True):
            shift = 0
            result = 0
            while True:
                if idx >= length:
                    raise ValueError("Truncated polyline string")
                byte = ord(encoded[idx]) - 63
                idx += 1
                result |= (byte & 0x1F) << shift
                shift += 5
                if byte < 0x20:
                    break
            delta = ~(result >> 1) if (result & 1) else (result >> 1)
            if is_lng:
                lng += delta
            else:
                lat += delta
        coords.append([round(lat / factor, 6), round(lng / factor, 6)])
    return coords


def _compute_overlap_pct(primary: list[list[float]], candidate: list[list[float]]) -> float:
    """Percentage of candidate coordinates within ~150 m grid cell of primary route."""
    if not primary or not candidate:
        return 0.0
    step = 0.0015  # ~165 m
    prim_cells = {(int(p[0] / step), int(p[1] / step)) for p in primary}
    hits = sum(1 for c in candidate if (int(c[0] / step), int(c[1] / step)) in prim_cells)
    return round(hits / len(candidate) * 100.0, 1)


class RoutingProxy:
    def __init__(
        self,
        settings: Settings,
        traffic_manager: TrafficStateManager,
        *,
        transport: httpx.BaseTransport | None = None,
        tomtom_client: TomTomClient | None = None,
        live_incidents_provider=None,
    ) -> None:
        self.settings = settings
        self.traffic_manager = traffic_manager
        self.transport = transport
        self.tomtom_client = tomtom_client or TomTomClient(settings, transport=transport)
        self.tomtom_routing = TomTomRoutingService(self.tomtom_client)
        self.live_incidents_provider = live_incidents_provider

    def _enrich_route(
        self,
        *,
        route_id: str,
        label: str,
        is_primary: bool,
        provider: str,
        costing_used: str,
        costing_note: str | None,
        mode: VehicleMode,
        distance_km: float,
        base_duration_min: float,
        geometry: list[list[float]],
        steps: list[ManeuverStep],
        warnings: list[str],
    ) -> RouteOption:
        if not geometry:
            raise ValueError("Route contains empty geometry")

        # Group consecutive polyline vertices into congestion segments (bounded chunk count).
        chunk_size = max(1, math.ceil((len(geometry) - 1) / 36)) if len(geometry) > 1 else 1
        segments: list[RouteSegmentCongestion] = []
        vc_values: list[float] = []
        delay_factors: list[float] = []

        idx = 0
        while idx < len(geometry) - 1:
            end_idx = min(len(geometry) - 1, idx + chunk_size)
            chunk = geometry[idx : end_idx + 1]
            mid = chunk[len(chunk) // 2]
            status = self.traffic_manager.evaluate_point(mid[0], mid[1])
            vc_values.append(float(status["vc_ratio"]))
            delay_factors.append(float(status["delay_factor"]))
            segments.append(
                RouteSegmentCongestion(
                    link_id=status["link_id"],
                    road_name=status["road_name"],
                    coordinates=chunk,
                    vc_ratio=float(status["vc_ratio"]),
                    state=status["state"],
                    color=status["color"],
                    has_incident=bool(status["has_incident"]),
                    source="MODELLED",
                )
            )
            idx = end_idx

        mean_vc = sum(vc_values) / len(vc_values) if vc_values else 0.0
        max_vc = max(vc_values) if vc_values else 0.0
        avg_delay_factor = sum(delay_factors) / len(delay_factors) if delay_factors else 1.0
        # Apply simulated BPR congestion multiplier cleanly over free-flow base duration.
        duration_min = (
            base_duration_min
            if mode == "walk"
            else max(base_duration_min, base_duration_min * avg_delay_factor)
        )
        delay_min = max(0.0, duration_min - base_duration_min)
        co2_kg = distance_km * VEHICLE_CO2_FACTOR[mode]

        return RouteOption(
            id=route_id,
            label=label,
            is_selected_default=is_primary,
            provider=provider,
            data_source_label=(
                f"{PROVIDER_LABELS[provider]} · Pedestrian route; vehicle BPR delay not applied"
                if mode == "walk"
                else f"{PROVIDER_LABELS[provider]} · Simulated BPR congestion"
            ),
            costing_used=costing_used,
            costing_note=costing_note,
            distance_km=round(distance_km, 2),
            base_duration_min=round(base_duration_min, 2),
            duration_min=round(duration_min, 2),
            delay_min=round(delay_min, 2),
            co2_kg=round(co2_kg, 2),
            mean_vc=round(mean_vc, 3),
            max_vc=round(max_vc, 3),
            traffic_mode="simulated_bpr",
            live_traffic_applied=False,
            traffic_delay_source=(
                "NOT_APPLICABLE (pedestrian ETA)"
                if mode == "walk"
                else "MODELLED (simulated BPR overlay)"
            ),
            data_sources={
                "geometry": "LIVE" if provider != "hyderabad_osmnx_graph" else "MODELLED",
                "duration": "ESTIMATED" if mode == "walk" else "MODELLED",
                "delay": "UNAVAILABLE" if mode == "walk" else "MODELLED",
                "congestion_overlay": "MODELLED",
                "vc_ratio": "MODELLED",
                "co2": "ESTIMATED",
            },
            geometry=geometry,
            segments=segments,
            steps=steps,
            warnings=warnings,
        )

    def _call_valhalla(
        self,
        url: str,
        req: RouteRequest,
        *,
        provider: str,
        params: dict[str, str] | None = None,
    ) -> list[RouteOption]:
        costing = VALHALLA_COSTING[req.mode]
        body = {
            "locations": [
                {"lat": req.origin.lat, "lon": req.origin.lng},
                {"lat": req.destination.lat, "lon": req.destination.lng},
            ],
            "costing": costing,
            "alternates": req.max_alternatives,
            "units": "kilometers",
        }
        with httpx.Client(
            timeout=self.settings.routing_timeout_s,
            transport=self.transport,
        ) as client:
            resp = client.post(url, params=params, json=body)
            resp.raise_for_status()
            data: dict[str, Any] = resp.json()

        trips = [data["trip"]] if "trip" in data else []
        for alt in data.get("alternates", []):
            if isinstance(alt, dict) and "trip" in alt:
                trips.append(alt["trip"])
        if not trips:
            raise ValueError("Valhalla response contained no trip geometry")

        options: list[RouteOption] = []
        for idx, trip in enumerate(trips[: 1 + req.max_alternatives]):
            legs = trip.get("legs", [])
            if not legs:
                continue
            geometry: list[list[float]] = []
            steps: list[ManeuverStep] = []
            for leg in legs:
                shape = leg.get("shape", "")
                if shape:
                    decoded = decode_polyline(shape, precision=6)
                    if geometry and decoded and geometry[-1] == decoded[0]:
                        geometry.extend(decoded[1:])
                    else:
                        geometry.extend(decoded)
                for m in leg.get("maneuvers", []):
                    street = None
                    if m.get("street_names"):
                        street = str(m["street_names"][0])
                    steps.append(
                        ManeuverStep(
                            instruction=str(m.get("instruction", "Continue")),
                            distance_km=round(float(m.get("length", 0.0)), 3),
                            duration_min=round(float(m.get("time", 0.0)) / 60.0, 2),
                            street_name=street,
                        )
                    )
            summary = trip.get("summary", {})
            dist_km = float(summary.get("length", 0.0))
            base_min = float(summary.get("time", 0.0)) / 60.0
            options.append(
                self._enrich_route(
                    route_id=f"{provider}_{idx}",
                    label="Primary route" if idx == 0 else f"Alternative {idx}",
                    is_primary=(idx == 0),
                    provider=provider,
                    costing_used=costing,
                    costing_note=None,
                    mode=req.mode,
                    distance_km=dist_km,
                    base_duration_min=base_min,
                    geometry=geometry,
                    steps=steps,
                    warnings=(
                        [
                            "Pedestrian access depends on provider map data; "
                            "simulated vehicle congestion is not included in the walking ETA."
                        ]
                        if req.mode == "walk"
                        else []
                    ),
                )
            )
        return options

    def _call_osrm(self, req: RouteRequest) -> list[RouteOption]:
        if req.mode == "walk":
            raise ValueError("The public OSRM endpoint only provides driving routes.")

        coords = (
            f"{req.origin.lng},{req.origin.lat};"
            f"{req.destination.lng},{req.destination.lat}"
        )
        url = f"{self.settings.osrm_url}/route/v1/driving/{coords}"
        params = {
            "overview": "full",
            "geometries": "geojson",
            "alternatives": "true" if req.max_alternatives > 0 else "false",
            "steps": "true",
        }
        with httpx.Client(
            timeout=self.settings.routing_timeout_s,
            transport=self.transport,
        ) as client:
            resp = client.get(url, params=params)
            resp.raise_for_status()
            data: dict[str, Any] = resp.json()

        raw_routes = data.get("routes", [])
        if not raw_routes:
            raise ValueError("OSRM response contained no routes")

        costing_note = None
        if req.mode != "car":
            costing_note = (
                f"OSRM public fallback uses 'driving' geometry; '{req.mode}' costing "
                "requires Valhalla."
            )

        options: list[RouteOption] = []
        for idx, route in enumerate(raw_routes[: 1 + req.max_alternatives]):
            geom_coords = route.get("geometry", {}).get("coordinates", [])
            geometry = [[round(float(lat), 6), round(float(lng), 6)] for lng, lat in geom_coords]
            steps: list[ManeuverStep] = []
            for leg in route.get("legs", []):
                for st in leg.get("steps", []):
                    man = st.get("maneuver", {})
                    mtype = str(man.get("type", "continue")).replace("_", " ").capitalize()
                    mod = str(man.get("modifier", "")).strip()
                    name = str(st.get("name", "")).strip() or None
                    instr = f"{mtype} {mod}".strip()
                    if name:
                        instr = f"{instr} onto {name}"
                    steps.append(
                        ManeuverStep(
                            instruction=instr,
                            distance_km=round(float(st.get("distance", 0.0)) / 1000.0, 3),
                            duration_min=round(float(st.get("duration", 0.0)) / 60.0, 2),
                            street_name=name,
                        )
                    )
            options.append(
                self._enrich_route(
                    route_id=f"osrm_{idx}",
                    label="Primary route" if idx == 0 else f"Alternative {idx}",
                    is_primary=(idx == 0),
                    provider="osrm_public",
                    costing_used="driving",
                    costing_note=costing_note,
                    mode=req.mode,
                    distance_km=float(route.get("distance", 0.0)) / 1000.0,
                    base_duration_min=float(route.get("duration", 0.0)) / 60.0,
                    geometry=geometry,
                    steps=steps,
                    warnings=[costing_note] if costing_note else [],
                )
            )
        return options

    def _call_local_graph(self, req: RouteRequest) -> list[RouteOption]:
        """Fallback routing on the shared Hyderabad OSMnx graph using penalized alternatives."""
        if req.mode == "walk":
            raise ValueError("The local Hyderabad graph does not validate pedestrian access.")

        hyd = load_network("hyderabad")

        def _snap(lat: float, lng: float) -> str:
            best_id = None
            best_d = math.inf
            for nid, node in hyd.nodes.items():
                d = (node.y - lat) ** 2 + (node.x - lng) ** 2
                if d < best_d:
                    best_d = d
                    best_id = nid
            if best_id is None:
                raise ValueError("Hyderabad graph is empty")
            return best_id

        orig_id = _snap(req.origin.lat, req.origin.lng)
        dest_id = _snap(req.destination.lat, req.destination.lng)

        active_state = self.traffic_manager.get_network_state("hyderabad")
        base_costs = self.traffic_manager.get_hyderabad_link_costs()
        penalized_costs = dict(base_costs)

        seen_paths: set[tuple[str, ...]] = set()
        options: list[RouteOption] = []
        warning = (
            "Routed on local Hyderabad arterial graph fallback (offline/demo mode). "
            "Connect Valhalla or Stadia API for full turn-by-turn street routing."
        )

        target_count = 1 + req.max_alternatives
        for idx in range(target_count):
            res = dijkstra_shortest_path(
                hyd,
                orig_id,
                dest_id,
                link_costs=penalized_costs,
                state=active_state,
            )
            if res.status != "success" or not res.link_ids:
                break
            sig = tuple(res.link_ids)
            if sig in seen_paths:
                break
            seen_paths.add(sig)

            geometry: list[list[float]] = []
            steps: list[ManeuverStep] = []
            last_road: str | None = None
            for lid in res.link_ids:
                lnk = hyd.link_map[lid]
                seg_geom = lnk.geometry
                if seg_geom:
                    if geometry and geometry[-1] == seg_geom[0]:
                        geometry.extend(seg_geom[1:])
                    else:
                        geometry.extend(seg_geom)
                road_label = lnk.name or lnk.highway or "arterial road"
                if road_label != last_road:
                    steps.append(
                        ManeuverStep(
                            instruction=f"Follow {road_label}",
                            distance_km=round(lnk.length_km, 3),
                            duration_min=round(base_costs.get(lid, lnk.free_flow_time_min), 2),
                            street_name=road_label,
                        )
                    )
                    last_road = road_label
                # Penalize used links so next iteration explores a distinct corridor.
                penalized_costs[lid] = penalized_costs.get(lid, lnk.free_flow_time_min) * 1.65

            if len(geometry) < 2:
                continue

            options.append(
                self._enrich_route(
                    route_id=f"local_graph_{idx}",
                    label="Primary route" if idx == 0 else f"Alternative {idx}",
                    is_primary=(idx == 0),
                    provider="hyderabad_osmnx_graph",
                    costing_used="arterial_bpr_graph",
                    costing_note=(
                        f"Graph fallback ignores fine-grained '{req.mode}' turn restrictions."
                        if req.mode != "car"
                        else None
                    ),
                    mode=req.mode,
                    distance_km=res.distance_km,
                    base_duration_min=res.free_flow_time_min,
                    geometry=geometry,
                    steps=steps[:40],
                    warnings=[warning],
                )
            )
        if not options:
            raise ValueError(
                "No connected route found between snapped Hyderabad graph nodes "
                "(check active road closures)."
            )
        return options

    def compute_routes(self, req: RouteRequest) -> RouteResponse:
        if req.mode == "walk" and req.prefer_local_graph:
            raise ValueError(
                "Walk mode requires Valhalla pedestrian routing; disable local graph mode."
            )

        attempted: list[str] = []
        options: list[RouteOption] = []
        primary_provider = ""
        provider_status: str | None = None
        fallback_warnings: list[str] = []

        if not req.prefer_local_graph:
            if self.tomtom_client.is_configured and req.mode != "walk":
                attempted.append("tomtom_routing")
                try:
                    options = self.tomtom_routing.compute_routes(req)
                    primary_provider = "tomtom_routing"
                except TomTomError as exc:
                    provider_status = f"TomTom routing unavailable: {exc}"
                    fallback_warnings.append(provider_status)
                    options = []
                except (httpx.HTTPError, ValueError, KeyError) as exc:
                    provider_status = f"TomTom routing error: {exc}"
                    fallback_warnings.append(provider_status)
                    options = []

            if not options and self.settings.valhalla_url:
                attempted.append("valhalla_self_hosted")
                try:
                    options = self._call_valhalla(
                        f"{self.settings.valhalla_url}/route",
                        req,
                        provider="valhalla_self_hosted",
                    )
                    primary_provider = "valhalla_self_hosted"
                except (httpx.HTTPError, ValueError, KeyError):
                    options = []

            if not options and self.settings.stadia_api_key:
                attempted.append("stadia_valhalla")
                try:
                    options = self._call_valhalla(
                        "https://api.stadiamaps.com/route/v1",
                        req,
                        provider="stadia_valhalla",
                        params={"api_key": self.settings.stadia_api_key},
                    )
                    primary_provider = "stadia_valhalla"
                except (httpx.HTTPError, ValueError, KeyError):
                    options = []

            if not options and self.settings.osrm_url and req.mode != "walk":
                attempted.append("osrm_public")
                try:
                    options = self._call_osrm(req)
                    primary_provider = "osrm_public"
                except (httpx.HTTPError, ValueError, KeyError):
                    options = []

        if not options:
            if req.mode == "walk":
                raise RoutingUnavailableError(
                    "Pedestrian routing is unavailable. Configure a Valhalla provider "
                    "(self-hosted or Stadia Maps); driving-only fallbacks are not used."
                )
            attempted.append("hyderabad_osmnx_graph")
            options = self._call_local_graph(req)
            primary_provider = "hyderabad_osmnx_graph"

        live_incidents: list[dict[str, Any]] = []
        if self.live_incidents_provider is not None:
            try:
                inc_res = self.live_incidents_provider()
                live_incidents = inc_res.get("incidents") or []
            except Exception:
                live_incidents = []
        modelled_incidents = self.traffic_manager.list_incidents("hyderabad")

        options = rank_and_explain_routes(
            options,
            priority=req.priority,
            live_incidents=live_incidents,
            modelled_incidents=modelled_incidents,
        )

        if fallback_warnings and options:
            options[0].warnings = list(dict.fromkeys([*fallback_warnings, *options[0].warnings]))

        # Compute overlap percentage against the recommended route for distinctness transparency.
        if len(options) > 1:
            prim_geom = options[0].geometry
            for opt in options[1:]:
                opt.overlap_with_primary_pct = _compute_overlap_pct(prim_geom, opt.geometry)

        is_live = primary_provider == "tomtom_routing"
        return RouteResponse(
            traffic_mode="live_tomtom" if is_live else "simulated_bpr",
            live_traffic_applied=is_live,
            provider_status=provider_status,
            priority=req.priority,
            provider_chain_attempted=attempted,
            primary_provider=primary_provider,
            mode=req.mode,
            simulation_hour=self.traffic_manager.hour,
            weather_factor=self.traffic_manager.weather_factor,
            active_incident_count=len(modelled_incidents),
            live_incident_count=len(live_incidents),
            attribution=(
                "Traffic & routing © TomTom · Map © OpenStreetMap contributors"
                if is_live
                else "© OpenStreetMap contributors"
            ),
            routes=options,
        )
