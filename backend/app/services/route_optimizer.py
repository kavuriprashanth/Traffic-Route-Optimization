"""Multi-criteria route ranking, incident exposure, and selection explainability."""

from __future__ import annotations

from typing import Any

from app.schemas import RouteOption

PRIORITY_WEIGHTS: dict[str, dict[str, float]] = {
    "fastest": {"time": 0.70, "delay": 0.15, "incidents": 0.10, "distance": 0.05, "co2": 0.00},
    "shortest": {"time": 0.20, "delay": 0.05, "incidents": 0.10, "distance": 0.65, "co2": 0.00},
    "low_congestion": {
        "time": 0.20,
        "delay": 0.45,
        "incidents": 0.30,
        "distance": 0.05,
        "co2": 0.00,
    },
    "eco": {"time": 0.10, "delay": 0.20, "incidents": 0.00, "distance": 0.20, "co2": 0.50},
    "balanced": {"time": 0.35, "delay": 0.25, "incidents": 0.20, "distance": 0.10, "co2": 0.10},
}


def count_route_incidents(
    geometry: list[list[float]],
    incidents: list[dict[str, Any]],
    *,
    cell_deg: float = 0.002,
) -> int:
    """Count incidents within ~220 m grid proximity of a route polyline."""
    if not geometry or not incidents:
        return 0
    cells = {(int(p[0] / cell_deg), int(p[1] / cell_deg)) for p in geometry}
    count = 0
    for inc in incidents:
        lat = inc.get("lat")
        lng = inc.get("lng")
        if lat is None or lng is None:
            continue
        cx, cy = int(float(lat) / cell_deg), int(float(lng) / cell_deg)
        if any(
            (cx + dx, cy + dy) in cells
            for dx in (-1, 0, 1)
            for dy in (-1, 0, 1)
        ):
            count += 1
    return count


def _norm(value: float, low: float, high: float) -> float:
    if high - low <= 1e-9:
        return 0.0
    return (value - low) / (high - low)


def rank_and_explain_routes(
    routes: list[RouteOption],
    *,
    priority: str,
    live_incidents: list[dict[str, Any]],
    modelled_incidents: list[dict[str, Any]],
) -> list[RouteOption]:
    """Score alternatives, mark #1 recommended, and generate a factual explanation."""
    if not routes:
        return routes

    weights = PRIORITY_WEIGHTS.get(priority, PRIORITY_WEIGHTS["fastest"])
    all_incs = list(live_incidents) + list(modelled_incidents)
    for r in routes:
        r.incident_exposure_count = count_route_incidents(r.geometry, all_incs)

    times = [r.duration_min for r in routes]
    delays = [r.delay_min for r in routes]
    dists = [r.distance_km for r in routes]
    co2s = [r.co2_kg for r in routes]
    inc_counts = [float(r.incident_exposure_count) for r in routes]

    for r in routes:
        cost = (
            weights["time"] * _norm(r.duration_min, min(times), max(times))
            + weights["delay"] * _norm(r.delay_min, min(delays), max(delays))
            + weights["incidents"]
            * _norm(float(r.incident_exposure_count), min(inc_counts), max(inc_counts))
            + weights["distance"] * _norm(r.distance_km, min(dists), max(dists))
            + weights["co2"] * _norm(r.co2_kg, min(co2s), max(co2s))
        )
        # Convert normalized penalty [0..1] to 0..100 score (higher is better).
        r.optimization_score = round((1.0 - cost) * 100.0, 1)

    ranked = sorted(routes, key=lambda r: (-r.optimization_score, r.duration_min, r.distance_km))
    best = ranked[0]
    runner_up = ranked[1] if len(ranked) > 1 else None

    for idx, r in enumerate(ranked):
        r.rank = idx + 1
        r.recommended = idx == 0
        r.is_selected_default = idx == 0
        r.label = "Recommended route" if idx == 0 else f"Alternative {idx}"

        if idx == 0:
            reasons: list[str] = []
            if runner_up is not None:
                dt = runner_up.duration_min - best.duration_min
                dd = runner_up.distance_km - best.distance_km
                dl = runner_up.delay_min - best.delay_min
                di = runner_up.incident_exposure_count - best.incident_exposure_count
                if dt > 0.2:
                    reasons.append(f"{dt:.1f} min faster than next best")
                elif dd > 0.2:
                    reasons.append(f"{dd:.1f} km shorter than next best")
                if dl > 0.3:
                    reasons.append(f"{dl:.1f} min less delay")
                if di > 0:
                    reasons.append(f"{di} fewer nearby incident(s)")
            if not reasons:
                reasons.append(
                    f"top score ({best.optimization_score:.1f}/100) for '{priority}' priority"
                )
            basis = (
                "live TomTom traffic data"
                if best.live_traffic_applied
                else "fallback routing + modelled BPR"
            )
            r.selection_reason = f"Selected using {basis}: " + ", ".join(reasons) + "."
        else:
            delta_t = r.duration_min - best.duration_min
            delta_d = r.distance_km - best.distance_km
            parts = []
            if delta_t >= 0.1:
                parts.append(f"+{delta_t:.1f} min")
            elif delta_t <= -0.1:
                parts.append(f"{delta_t:.1f} min")
            if delta_d >= 0.1:
                parts.append(f"+{delta_d:.1f} km")
            elif delta_d <= -0.1:
                parts.append(f"{delta_d:.1f} km")
            diff = ", ".join(parts) if parts else "similar ETA & distance"
            r.selection_reason = (
                f"Alternative option ({diff} vs recommended; "
                f"{r.incident_exposure_count} nearby incident(s))."
            )

    return ranked
