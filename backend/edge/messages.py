"""Sensor message contract shared by simulation and hardware adapters."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

SensorSource = Literal["live", "simulated"]
SensorPosition = Literal["entry", "exit"]


@dataclass(frozen=True, slots=True)
class SensorMessage:
    sensor_id: str
    route: str
    position: SensorPosition
    count: int
    seq: int
    timestamp: float
    source: SensorSource

    def as_dict(self) -> dict[str, str | int | float]:
        return {
            "sensor_id": self.sensor_id,
            "route": self.route,
            "position": self.position,
            "count": self.count,
            "seq": self.seq,
            "timestamp": self.timestamp,
            "source": self.source,
        }
