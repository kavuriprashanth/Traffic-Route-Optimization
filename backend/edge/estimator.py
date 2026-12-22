"""Route flow, occupancy, and matched sensor travel-time estimates."""

from __future__ import annotations

from collections import defaultdict, deque
from dataclasses import dataclass

from edge.config import EdgeConfig
from edge.messages import SensorMessage


@dataclass(frozen=True, slots=True)
class DataEstimate:
    label: str
    timestamp: float
    flow_vehicles_per_hour: dict[str, float]
    occupancy_vehicles: dict[str, int]
    travel_time_min: dict[str, float | None]
    source_labels: tuple[str, ...]

    def as_dict(self) -> dict[str, object]:
        return {
            "label": self.label,
            "timestamp": self.timestamp,
            "flow_vehicles_per_hour": self.flow_vehicles_per_hour,
            "occupancy_vehicles": self.occupancy_vehicles,
            "travel_time_min": self.travel_time_min,
            "source_labels": self.source_labels,
        }


class StateEstimator:
    def __init__(self, config: EdgeConfig) -> None:
        self._config = config
        self._entries: dict[str, deque[float]] = defaultdict(deque)
        self._flow_entries: dict[str, deque[float]] = defaultdict(deque)
        self._travel_times: dict[str, deque[tuple[float, float]]] = defaultdict(deque)
        self._sources: set[str] = set()

    def update(
        self, messages: tuple[SensorMessage, ...] | list[SensorMessage], *, now: float
    ) -> DataEstimate:
        ordered = sorted(messages, key=lambda message: (message.timestamp, message.seq))
        for message in ordered:
            self._sources.add(message.source)
            if message.position == "entry":
                for _ in range(message.count):
                    self._entries[message.route].append(float(message.timestamp))
                    self._flow_entries[message.route].append(float(message.timestamp))
            else:
                for _ in range(message.count):
                    entry_time = self._entries[message.route].popleft()
                    self._travel_times[message.route].append(
                        (float(message.timestamp), float(message.timestamp) - entry_time)
                    )

        flow: dict[str, float] = {}
        occupancy: dict[str, int] = {}
        travel_time: dict[str, float | None] = {}
        for route in self._config.routes:
            route_id = route.route_id
            flow_events = self._flow_entries[route_id]
            while flow_events and now - flow_events[0] > self._config.flow_window_seconds:
                flow_events.popleft()
            while (
                self._entries[route_id]
                and now - self._entries[route_id][0] > self._config.max_travel_time_seconds
            ):
                self._entries[route_id].popleft()
            times = self._travel_times[route_id]
            while times and now - times[0][0] > self._config.travel_time_window_seconds:
                times.popleft()
            flow[route_id] = len(flow_events) * 3600.0 / self._config.flow_window_seconds
            occupancy[route_id] = len(self._entries[route_id])
            travel_time[route_id] = (
                sum(duration for _, duration in times) / len(times) / 60.0 if times else None
            )

        return DataEstimate(
            label="estimate",
            timestamp=now,
            flow_vehicles_per_hour=flow,
            occupancy_vehicles=occupancy,
            travel_time_min=travel_time,
            source_labels=tuple(sorted(self._sources)),
        )
