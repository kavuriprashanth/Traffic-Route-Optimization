"""Health- and quality-gated route-sign decisions with an audit trail."""

from __future__ import annotations

import json
import math
import subprocess
import sys
import time
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Callable

from edge.config import EdgeConfig
from edge.estimator import StateEstimator
from edge.health import HealthChecker
from edge.messages import SensorMessage
from edge.network import DESTINATION, ORIGIN, build_network, route_link_id
from graph.models import RoadNetwork
from solvers.frank_wolfe import run_frank_wolfe
from solvers.shortest_path import yen_k_shortest_paths
from solvers.types import TripRequest, evaluate_assignment


@dataclass(frozen=True, slots=True)
class CandidateOutcome:
    route: str | None
    tstt: float | None
    runtime_ms: float
    failure_reason: str | None = None


@dataclass(frozen=True, slots=True)
class DecisionRecord:
    timestamp: float
    inputs: dict[str, object]
    health: dict[str, object]
    lower_bound_tstt: float | None
    gap_pct: float | None
    current_tstt: float | None
    candidate_tstt: float | None
    candidate_runtime_ms: float | None
    improvement_pct: float | None
    current_route: str
    resulting_route: str
    proposed_route: str | None
    outcome: str
    reason: str

    def as_dict(self) -> dict[str, object]:
        return asdict(self)


@dataclass(frozen=True, slots=True)
class GateResult:
    route: str
    outcome: str
    reason: str
    record: DecisionRecord


CandidateRunner = Callable[[EdgeConfig, float], CandidateOutcome]


class DecisionGate:
    def __init__(
        self,
        config: EdgeConfig,
        *,
        audit_log_path: str | Path | None = None,
        candidate_runner: CandidateRunner | None = None,
    ) -> None:
        self._config = config
        self._network: RoadNetwork = build_network(config)
        self._health_checker = HealthChecker(config)
        self._estimator = StateEstimator(config)
        self._candidate_runner = candidate_runner
        self._audit_log_path = Path(audit_log_path) if audit_log_path is not None else None
        self.records: list[DecisionRecord] = []
        self.current_route = config.initial_route
        self._last_change_timestamp: float | None = None

    def decide(self, messages: list[SensorMessage], *, now: float) -> GateResult:
        route_before_decision = self.current_route
        health = self._health_checker.check(messages, now=now)
        estimate = self._estimator.update(health.accepted_messages, now=now)
        lower_bound: float | None = None
        gap: float | None = None
        current_tstt: float | None = None
        candidate_tstt: float | None = None
        candidate_runtime_ms: float | None = None
        improvement: float | None = None
        proposed_route: str | None = None
        outcome = "hold"
        reason = "No decision condition evaluated."
        demand = sum(estimate.flow_vehicles_per_hour.values())

        if not health.healthy:
            outcome = "safe_default"
            proposed_route = self._config.safe_default_route
            reason = "Sensor data is unhealthy."
            if self.current_route != self._config.safe_default_route:
                self.current_route = self._config.safe_default_route
                self._last_change_timestamp = now
        elif demand <= 0.0:
            reason = "No observed entry demand in the configured flow window."
        else:
            od_demand = {(ORIGIN, DESTINATION): demand}
            bound_result = run_frank_wolfe(
                self._network,
                od_demand,
                mode="system_optimum",
            )
            lower_bound = bound_result.lower_bound_tstt
            trip = TripRequest("aggregate-demand", ORIGIN, DESTINATION, demand=demand)
            runner = self._candidate_runner or self._run_candidate
            candidate = runner(self._config, demand)
            candidate_tstt = candidate.tstt
            candidate_runtime_ms = candidate.runtime_ms
            proposed_route = candidate.route

            if (
                candidate.failure_reason is not None
                or candidate.route not in {"A", "B"}
                or candidate.tstt is None
                or not math.isfinite(candidate.tstt)
                or candidate.tstt < 0.0
                or not math.isfinite(candidate.runtime_ms)
                or candidate.runtime_ms < 0.0
            ):
                reason = candidate.failure_reason or "Candidate solver returned invalid output."
            else:
                gap = _gap_pct(candidate_tstt, lower_bound)
                current_tstt = self._route_tstt(trip, self.current_route)
                improvement = (
                    (current_tstt - candidate_tstt) / current_tstt * 100.0
                    if current_tstt > 0.0
                    else 0.0
                )
                if gap > self._config.gap_threshold_pct:
                    reason = "Candidate optimality gap exceeds the configured threshold."
                elif candidate.route == self.current_route:
                    reason = "Candidate route matches the current sign."
                elif improvement < self._config.hysteresis_margin_pct:
                    reason = "Improvement is below the configured hysteresis margin."
                elif (
                    self._last_change_timestamp is not None
                    and now - self._last_change_timestamp < self._config.minimum_hold_seconds
                ):
                    reason = "Minimum sign hold time has not elapsed."
                else:
                    self.current_route = candidate.route
                    self._last_change_timestamp = now
                    outcome = "changed"
                    reason = "Healthy data and all decision thresholds passed."

        record = DecisionRecord(
            timestamp=now,
            inputs={
                "messages": [message.as_dict() for message in messages],
                "estimate": estimate.as_dict(),
                "demand_vehicles_per_hour": demand,
            },
            health={
                "healthy": health.healthy,
                "issues": [asdict(issue) for issue in health.issues],
            },
            lower_bound_tstt=lower_bound,
            gap_pct=gap,
            current_tstt=current_tstt,
            candidate_tstt=candidate_tstt,
            candidate_runtime_ms=candidate_runtime_ms,
            improvement_pct=improvement,
            current_route=route_before_decision,
            resulting_route=self.current_route,
            proposed_route=proposed_route,
            outcome=outcome,
            reason=reason,
        )
        self.records.append(record)
        if self._audit_log_path is not None:
            self._audit_log_path.parent.mkdir(parents=True, exist_ok=True)
            with self._audit_log_path.open("a", encoding="utf-8") as audit_file:
                audit_file.write(json.dumps(record.as_dict(), sort_keys=True) + "\n")
        return GateResult(self.current_route, outcome, reason, record)

    def _route_tstt(self, trip: TripRequest, route_id: str) -> float:
        paths = yen_k_shortest_paths(self._network, ORIGIN, DESTINATION, k=2)
        route_path = next(path for path in paths if route_link_id(route_id) in path.link_ids)
        _, metrics, _ = evaluate_assignment(
            self._network,
            [trip],
            [route_path],
            overload_weight=self._config.overload_weight,
        )
        return metrics.tstt

    def _run_candidate(self, config: EdgeConfig, demand: float) -> CandidateOutcome:
        payload = {
            "routes": [asdict(route) for route in config.routes],
            "demand": demand,
            "population_size": config.candidate_population_size,
            "generations": config.candidate_generations,
            "seed": config.candidate_seed,
            "overload_weight": config.overload_weight,
        }
        started = time.perf_counter()
        try:
            completed = subprocess.run(
                [sys.executable, "-m", "edge.candidate_worker"],
                input=json.dumps(payload),
                capture_output=True,
                cwd=Path(__file__).resolve().parent.parent,
                text=True,
                timeout=config.candidate_timeout_seconds,
                check=False,
            )
        except subprocess.TimeoutExpired:
            elapsed_ms = (time.perf_counter() - started) * 1000.0
            return CandidateOutcome(None, None, elapsed_ms, "Candidate solver timed out.")

        elapsed_ms = (time.perf_counter() - started) * 1000.0
        if completed.returncode != 0:
            detail = completed.stderr.strip() or f"worker exited with {completed.returncode}"
            return CandidateOutcome(None, None, elapsed_ms, f"Candidate solver failed: {detail}")
        try:
            result = json.loads(completed.stdout)
            return CandidateOutcome(
                route=str(result["route"]),
                tstt=float(result["tstt"]),
                runtime_ms=elapsed_ms,
            )
        except (json.JSONDecodeError, KeyError, TypeError, ValueError) as error:
            return CandidateOutcome(
                None, None, elapsed_ms, f"Invalid candidate solver output: {error}"
            )


def _gap_pct(candidate_tstt: float | None, lower_bound: float) -> float:
    if candidate_tstt is None or lower_bound <= 0.0:
        return 0.0
    return max(0.0, (candidate_tstt - lower_bound) / lower_bound * 100.0)
