"""
Multi-objective fitness evaluation for QIGA traffic routing.
Evaluates cost = w_time*T_norm + w_cong*C_norm + w_dist*D_norm + w_fuel*F_norm + w_emis*E_norm + incident_penalty.
"""
from typing import Dict, Any, Optional

DEFAULT_WEIGHTS = {
    "timeWeight": 0.35,
    "congestionWeight": 0.30,
    "distanceWeight": 0.15,
    "fuelWeight": 0.10,
    "emissionsWeight": 0.10
}

DEFAULT_BASELINES = {
    "max_time": 30.0,
    "max_vc": 1.5,
    "max_distance": 25.0,
    "max_fuel": 2.5,
    "max_co2": 6.0
}


def evaluate_fitness(
    metrics: Dict[str, Any],
    weights: Optional[Dict[str, float]] = None,
    baselines: Optional[Dict[str, float]] = None
) -> float:
    """
    Computes scalarized multi-objective Pareto fitness score (lower is better).
    Normalizes against query-level baselines (or reference network baselines) so
    every objective varies meaningfully across candidate paths.
    """
    w = dict(DEFAULT_WEIGHTS)
    if weights:
        w.update(weights)

    ref = dict(DEFAULT_BASELINES)
    if baselines:
        ref.update(baselines)

    travel_time = float(metrics.get("tstt", metrics.get("travelTimeMins", metrics.get("avg_travel_time", 0.0))))
    vc_ratio = float(metrics.get("max_vc", metrics.get("maxVcRatio", 0.0)))
    distance = float(metrics.get("distance", metrics.get("distanceKm", 0.0)))
    fuel = float(metrics.get("fuel", metrics.get("fuelLitres", 0.0)))
    co2 = float(metrics.get("co2_kg", metrics.get("co2Kg", 0.0)))
    bottlenecks = float(metrics.get("severe_bottlenecks", metrics.get("severeBottlenecks", 0)))

    norm_time = travel_time / max(float(ref.get("max_time", 30.0)), 1e-6)
    norm_cong = vc_ratio / max(float(ref.get("max_vc", 1.5)), 1e-6)
    norm_dist = distance / max(float(ref.get("max_distance", 25.0)), 1e-6)
    norm_fuel = fuel / max(float(ref.get("max_fuel", 2.5)), 1e-6)
    norm_co2 = co2 / max(float(ref.get("max_co2", 6.0)), 1e-6)

    score = (
        (float(w.get("timeWeight", 0.35)) * norm_time)
        + (float(w.get("congestionWeight", 0.30)) * norm_cong)
        + (float(w.get("distanceWeight", 0.15)) * norm_dist)
        + (float(w.get("fuelWeight", 0.10)) * norm_fuel)
        + (float(w.get("emissionsWeight", 0.10)) * norm_co2)
        + (bottlenecks * 0.5)
    )

    return float(round(score, 4))
