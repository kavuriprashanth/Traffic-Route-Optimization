"""All route parameters and tunable thresholds for the edge prototype."""

from __future__ import annotations

import math
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class RouteConfig:
    route_id: str
    length_km: float
    free_flow_time_min: float
    capacity_vehicles_per_hour: float
    bpr_b: float = 0.15
    bpr_power: float = 4.0

    def __post_init__(self) -> None:
        if self.route_id not in {"A", "B"}:
            raise ValueError("route_id must be 'A' or 'B'.")
        if not all(
            math.isfinite(value)
            for value in (
                self.length_km,
                self.free_flow_time_min,
                self.capacity_vehicles_per_hour,
                self.bpr_b,
                self.bpr_power,
            )
        ):
            raise ValueError("Route parameters must be finite.")
        if self.length_km <= 0.0 or self.free_flow_time_min <= 0.0:
            raise ValueError("Route length and free-flow time must be positive.")
        if self.capacity_vehicles_per_hour <= 0.0:
            raise ValueError("Route capacity must be positive.")
        if self.bpr_b < 0.0 or self.bpr_power <= 0.0:
            raise ValueError("BPR b must be non-negative and BPR power must be positive.")


@dataclass(frozen=True, slots=True)
class EdgeConfig:
    routes: tuple[RouteConfig, RouteConfig] = (
        RouteConfig("A", 3.0, 5.0, 240.0),
        RouteConfig("B", 4.0, 6.0, 360.0),
    )
    stale_after_seconds: float = 30.0
    future_tolerance_seconds: float = 2.0
    flow_window_seconds: float = 60.0
    travel_time_window_seconds: float = 600.0
    max_count_per_message: int = 100
    max_occupancy_vehicles_per_route: int = 500
    max_travel_time_seconds: float = 1800.0
    max_sequence_number: int = 2**31 - 1
    gap_threshold_pct: float = 10.0
    hysteresis_margin_pct: float = 5.0
    minimum_hold_seconds: float = 30.0
    candidate_timeout_seconds: float = 3.0
    candidate_population_size: int = 12
    candidate_generations: int = 12
    candidate_seed: int = 42
    overload_weight: float = 5.0
    connector_capacity: float = 1_000_000_000.0
    safe_default_route: str = "A"
    initial_route: str = "A"

    def __post_init__(self) -> None:
        if tuple(route.route_id for route in self.routes) != ("A", "B"):
            raise ValueError("routes must be configured once each, in A then B order.")
        numeric_thresholds = (
            self.stale_after_seconds,
            self.future_tolerance_seconds,
            self.flow_window_seconds,
            self.travel_time_window_seconds,
            self.max_travel_time_seconds,
            self.gap_threshold_pct,
            self.hysteresis_margin_pct,
            self.minimum_hold_seconds,
            self.candidate_timeout_seconds,
            self.overload_weight,
            self.connector_capacity,
        )
        if not all(math.isfinite(value) for value in numeric_thresholds):
            raise ValueError("Configured thresholds and capacities must be finite.")
        if (
            min(
                self.stale_after_seconds,
                self.flow_window_seconds,
                self.travel_time_window_seconds,
                self.max_travel_time_seconds,
                self.candidate_timeout_seconds,
            )
            <= 0.0
        ):
            raise ValueError("Time windows and candidate timeout must be positive.")
        if self.future_tolerance_seconds < 0.0:
            raise ValueError("future_tolerance_seconds must be non-negative.")
        if self.max_count_per_message < 0 or self.max_occupancy_vehicles_per_route < 0:
            raise ValueError("Count and occupancy limits must be non-negative.")
        if self.max_sequence_number < 1:
            raise ValueError("max_sequence_number must be positive.")
        if self.gap_threshold_pct < 0.0 or self.hysteresis_margin_pct < 0.0:
            raise ValueError("Gap and hysteresis thresholds must be non-negative.")
        if self.minimum_hold_seconds < 0.0:
            raise ValueError("minimum_hold_seconds must be non-negative.")
        if self.candidate_population_size < 4 or self.candidate_generations < 1:
            raise ValueError("Candidate population and generations are too small.")
        if self.overload_weight < 0.0:
            raise ValueError("overload_weight must be non-negative.")
        if self.connector_capacity <= 0.0:
            raise ValueError("connector_capacity must be positive.")
        if self.safe_default_route not in {"A", "B"} or self.initial_route not in {"A", "B"}:
            raise ValueError("safe_default_route and initial_route must be 'A' or 'B'.")

    @property
    def expected_sensors(self) -> dict[str, tuple[str, str]]:
        return {f"{route.route_id}_entry": (route.route_id, "entry") for route in self.routes} | {
            f"{route.route_id}_exit": (route.route_id, "exit") for route in self.routes
        }

    def route(self, route_id: str) -> RouteConfig:
        for route in self.routes:
            if route.route_id == route_id:
                return route
        raise ValueError(f"Unknown route {route_id!r}.")


DEFAULT_CONFIG = EdgeConfig()
