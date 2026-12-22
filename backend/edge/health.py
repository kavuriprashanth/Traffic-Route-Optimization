"""Sensor freshness, sequence, and plausibility checks."""

from __future__ import annotations

import math
from collections import defaultdict, deque
from dataclasses import dataclass

from edge.config import EdgeConfig
from edge.messages import SensorMessage


@dataclass(frozen=True, slots=True)
class HealthIssue:
    code: str
    sensor_id: str | None
    detail: str


@dataclass(frozen=True, slots=True)
class HealthReport:
    healthy: bool
    issues: tuple[HealthIssue, ...]
    accepted_messages: tuple[SensorMessage, ...]


class HealthChecker:
    def __init__(self, config: EdgeConfig) -> None:
        self._config = config
        self._last_sequence: dict[str, int] = {}
        self._last_timestamp: dict[str, float] = {}
        self._active_entries: dict[str, deque[float]] = defaultdict(deque)

    def check(self, messages: list[SensorMessage], *, now: float) -> HealthReport:
        issues: list[HealthIssue] = []
        accepted: list[SensorMessage] = []
        seen_sequences: set[tuple[str, int]] = set()
        latest_sequences: dict[str, int] = {}
        for message in messages:
            if isinstance(message.seq, int) and not isinstance(message.seq, bool):
                latest_sequences[message.sensor_id] = max(
                    latest_sequences.get(message.sensor_id, 0), message.seq
                )
        present_sensors = {message.sensor_id for message in messages}
        for sensor_id in sorted(set(self._config.expected_sensors) - present_sensors):
            issues.append(HealthIssue("missing", sensor_id, "No reading received for this sensor."))

        for route_id, active in self._active_entries.items():
            while active and now - active[0] > self._config.max_travel_time_seconds:
                active.popleft()
                issues.append(
                    HealthIssue(
                        "implausible",
                        f"{route_id}_entry",
                        "An unmatched entry exceeded the configured travel-time limit.",
                    )
                )

        ordered = sorted(messages, key=_message_order)
        for message in ordered:
            expected = self._config.expected_sensors.get(message.sensor_id)
            if expected is None:
                issues.append(HealthIssue("implausible", message.sensor_id, "Unknown sensor ID."))
                continue
            if (message.route, message.position) != expected:
                issues.append(
                    HealthIssue(
                        "implausible", message.sensor_id, "Route or position does not match sensor."
                    )
                )
                continue
            if message.source not in {"live", "simulated"}:
                issues.append(
                    HealthIssue("implausible", message.sensor_id, "Unknown message source.")
                )
                continue
            if (
                isinstance(message.count, bool)
                or not isinstance(message.count, int)
                or message.count < 0
                or message.count > self._config.max_count_per_message
            ):
                issues.append(
                    HealthIssue(
                        "implausible", message.sensor_id, "Count is outside configured limits."
                    )
                )
                continue
            if (
                isinstance(message.seq, bool)
                or not isinstance(message.seq, int)
                or message.seq < 1
                or message.seq > self._config.max_sequence_number
            ):
                issues.append(
                    HealthIssue(
                        "implausible", message.sensor_id, "Sequence is outside configured limits."
                    )
                )
                continue
            if (
                isinstance(message.timestamp, bool)
                or not isinstance(message.timestamp, (int, float))
                or not math.isfinite(message.timestamp)
            ):
                issues.append(
                    HealthIssue("implausible", message.sensor_id, "Timestamp is not finite.")
                )
                continue
            if message.timestamp > now + self._config.future_tolerance_seconds:
                issues.append(
                    HealthIssue(
                        "implausible", message.sensor_id, "Timestamp is too far in the future."
                    )
                )
                continue
            if (
                message.seq == latest_sequences[message.sensor_id]
                and now - message.timestamp > self._config.stale_after_seconds
            ):
                issues.append(
                    HealthIssue("stale", message.sensor_id, "Reading exceeds the freshness limit.")
                )
                continue

            sequence_key = (message.sensor_id, message.seq)
            if sequence_key in seen_sequences or message.seq <= self._last_sequence.get(
                message.sensor_id, 0
            ):
                issues.append(
                    HealthIssue("duplicate", message.sensor_id, "Sequence was already observed.")
                )
                continue
            last_timestamp = self._last_timestamp.get(message.sensor_id)
            if last_timestamp is not None and message.timestamp < last_timestamp:
                issues.append(
                    HealthIssue("implausible", message.sensor_id, "Timestamp moved backwards.")
                )
                continue

            if message.position == "entry":
                projected = len(self._active_entries[message.route]) + message.count
                if projected > self._config.max_occupancy_vehicles_per_route:
                    issues.append(
                        HealthIssue(
                            "implausible", message.sensor_id, "Route occupancy exceeds its limit."
                        )
                    )
                    continue
            else:
                active = self._active_entries[message.route]
                if message.count > len(active):
                    issues.append(
                        HealthIssue(
                            "implausible",
                            message.sensor_id,
                            "Exit count exceeds unmatched entries.",
                        )
                    )
                    continue
                unmatched = list(active)
                if any(
                    message.timestamp - unmatched.pop(0) > self._config.max_travel_time_seconds
                    for _ in range(message.count)
                ):
                    issues.append(
                        HealthIssue(
                            "implausible", message.sensor_id, "Travel time exceeds its limit."
                        )
                    )
                    continue

            seen_sequences.add(sequence_key)
            self._last_sequence[message.sensor_id] = message.seq
            self._last_timestamp[message.sensor_id] = float(message.timestamp)
            if message.position == "entry":
                self._active_entries[message.route].extend(
                    [float(message.timestamp)] * message.count
                )
            else:
                for _ in range(message.count):
                    self._active_entries[message.route].popleft()
            accepted.append(message)

        return HealthReport(not issues, tuple(issues), tuple(accepted))


def _message_order(message: SensorMessage) -> tuple[float, int]:
    timestamp = message.timestamp
    seq = message.seq
    safe_timestamp = (
        float(timestamp)
        if isinstance(timestamp, (int, float))
        and not isinstance(timestamp, bool)
        and math.isfinite(timestamp)
        else math.inf
    )
    safe_sequence = seq if isinstance(seq, int) and not isinstance(seq, bool) else 0
    return safe_timestamp, safe_sequence
