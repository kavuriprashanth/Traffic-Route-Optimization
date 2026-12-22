"""Seeded, explicitly labelled synthetic sensor-message generator."""

from __future__ import annotations

import math
import random

from edge.config import EdgeConfig
from edge.messages import SensorMessage
from graph.bpr import bpr_travel_time
from graph.models import LinkData


class TrafficSimulator:
    def __init__(self, config: EdgeConfig, *, seed: int) -> None:
        self._config = config
        self._random = random.Random(seed)
        self._sequences = {sensor_id: 0 for sensor_id in config.expected_sensors}
        self._pending_exits: list[tuple[str, float]] = []

    def generate_window(
        self,
        *,
        start_timestamp: float,
        interval_seconds: float,
        vehicle_count: int,
        route_shares: dict[str, float] | None = None,
    ) -> list[SensorMessage]:
        if (
            not math.isfinite(start_timestamp)
            or not math.isfinite(interval_seconds)
            or interval_seconds <= 0.0
            or isinstance(vehicle_count, bool)
            or not isinstance(vehicle_count, int)
            or vehicle_count < 0
        ):
            raise ValueError("interval_seconds must be positive and vehicle_count non-negative.")
        shares = route_shares or {route.route_id: 1.0 for route in self._config.routes}
        if set(shares) != {route.route_id for route in self._config.routes}:
            raise ValueError("route_shares must specify routes A and B.")
        if (
            any(not math.isfinite(value) or value < 0.0 for value in shares.values())
            or sum(shares.values()) <= 0.0
        ):
            raise ValueError("route_shares must be non-negative and have a positive sum.")

        route_counts = {route.route_id: 0 for route in self._config.routes}
        assignments: list[tuple[str, float, float]] = []
        route_ids = [route.route_id for route in self._config.routes]
        weights = [shares[route_id] for route_id in route_ids]
        for _ in range(vehicle_count):
            route_id = self._random.choices(route_ids, weights=weights, k=1)[0]
            entry_time = start_timestamp + self._random.uniform(0.0, interval_seconds)
            route_counts[route_id] += 1
            route = self._config.route(route_id)
            flow = route_counts[route_id] * 3600.0 / interval_seconds
            travel_seconds = (
                bpr_travel_time(
                    _as_link(route),
                    flow,
                )
                * 60.0
            )
            assignments.append((route_id, entry_time, travel_seconds))

        window_end = start_timestamp + interval_seconds
        events: dict[tuple[str, str], list[float]] = {
            (route.route_id, position): []
            for route in self._config.routes
            for position in ("entry", "exit")
        }
        due_exits = [
            (route_id, timestamp)
            for route_id, timestamp in self._pending_exits
            if timestamp <= window_end
        ]
        self._pending_exits = [
            (route_id, timestamp)
            for route_id, timestamp in self._pending_exits
            if timestamp > window_end
        ]
        for route_id, timestamp in due_exits:
            events[(route_id, "exit")].append(timestamp)
        for route_id, entry_time, travel_seconds in assignments:
            events[(route_id, "entry")].append(entry_time)
            exit_time = entry_time + travel_seconds
            if exit_time <= window_end:
                events[(route_id, "exit")].append(exit_time)
            else:
                self._pending_exits.append((route_id, exit_time))

        messages: list[SensorMessage] = []
        for route in self._config.routes:
            route_id = route.route_id
            for position in ("entry", "exit"):
                sensor_id = f"{route_id}_{position}"
                for timestamp in sorted(events[(route_id, position)]):
                    self._sequences[sensor_id] += 1
                    messages.append(
                        SensorMessage(
                            sensor_id=sensor_id,
                            route=route_id,
                            position=position,
                            count=1,
                            seq=self._sequences[sensor_id],
                            timestamp=timestamp,
                            source="simulated",
                        )
                    )
                self._sequences[sensor_id] += 1
                messages.append(
                    SensorMessage(
                        sensor_id=sensor_id,
                        route=route_id,
                        position=position,
                        count=0,
                        seq=self._sequences[sensor_id],
                        timestamp=window_end,
                        source="simulated",
                    )
                )
        return sorted(
            messages, key=lambda message: (message.timestamp, message.sensor_id, message.seq)
        )


def _as_link(route):
    return LinkData(
        id=f"route_{route.route_id}",
        from_node="route",
        to_node="destination",
        length_km=route.length_km,
        free_flow_time_min=route.free_flow_time_min,
        capacity=route.capacity_vehicles_per_hour,
        bpr_b=route.bpr_b,
        bpr_power=route.bpr_power,
    )
