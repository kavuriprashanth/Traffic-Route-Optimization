"""Bureau of Public Roads (BPR) latency function using per-link parameters.

Formula:
    t(v) = t0 * (1 + b * (v / C_eff) ** power)

Every link supplies its own ``bpr_b`` (alpha) and ``bpr_power`` (beta) directly
from the dataset rather than overriding them with global defaults.
"""

from __future__ import annotations

import math

from graph.models import LinkData

MIN_WEATHER_FACTOR = 0.25
MIN_EFFECTIVE_CAPACITY = 1e-6


def effective_capacity(
    link: LinkData,
    *,
    weather_factor: float = 1.0,
    incident_multiplier: float = 1.0,
) -> float:
    """Compute effective link capacity after weather and incident multipliers."""
    safe_weather = max(float(weather_factor), MIN_WEATHER_FACTOR)
    safe_incident = max(float(incident_multiplier), 0.0)
    if safe_incident == 0.0:
        return MIN_EFFECTIVE_CAPACITY
    return max(float(link.capacity) * safe_weather * safe_incident, MIN_EFFECTIVE_CAPACITY)


def bpr_travel_time(
    link: LinkData,
    volume: float,
    *,
    weather_factor: float = 1.0,
    incident_multiplier: float = 1.0,
) -> float:
    """Evaluate BPR travel time on ``link`` using the link's own ``b`` and ``power``."""
    if volume < 0:
        raise ValueError(f"Link volume must be non-negative, got {volume} on link {link.id}")
    if link.free_flow_time_min < 0:
        raise ValueError(f"Link free_flow_time_min must be non-negative on link {link.id}")
    if link.bpr_b < 0 or link.bpr_power < 0:
        raise ValueError(f"BPR parameters must be non-negative on link {link.id}")

    cap = effective_capacity(
        link,
        weather_factor=weather_factor,
        incident_multiplier=incident_multiplier,
    )
    vc = float(volume) / cap
    return float(link.free_flow_time_min) * (1.0 + float(link.bpr_b) * math.pow(vc, link.bpr_power))


def bpr_integral(
    link: LinkData,
    volume: float,
    *,
    weather_factor: float = 1.0,
    incident_multiplier: float = 1.0,
) -> float:
    """Integral of BPR latency from 0 to ``volume`` (Beckmann UE objective term).

    integral_0^v t(w) dw = t0 * (v + b * v^(power + 1) / ((power + 1) * C_eff^power))
    """
    if volume < 0:
        raise ValueError(f"Link volume must be non-negative, got {volume} on link {link.id}")
    cap = effective_capacity(
        link,
        weather_factor=weather_factor,
        incident_multiplier=incident_multiplier,
    )
    power = float(link.bpr_power)
    b = float(link.bpr_b)
    v = float(volume)
    return float(link.free_flow_time_min) * (
        v + (b / (power + 1.0)) * v * math.pow(v / cap, power)
    )


def classify_vc(vc_ratio: float) -> str:
    """Classify Volume-to-Capacity ratio into Meridian's four status bands."""
    if vc_ratio < 0.5:
        return "free"
    if vc_ratio < 0.8:
        return "moderate"
    if vc_ratio < 1.0:
        return "heavy"
    return "severe"
