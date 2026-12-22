from __future__ import annotations

import json

import pytest

from edge.config import DEFAULT_CONFIG, EdgeConfig, RouteConfig
from edge.decision import CandidateOutcome, DecisionGate
from edge.estimator import StateEstimator
from edge.health import HealthChecker
from edge.messages import SensorMessage
from edge.network import DESTINATION, ORIGIN, build_network
from edge.simulator import TrafficSimulator
from solvers.frank_wolfe import run_frank_wolfe
from solvers.types import TripRequest


def _message(
    sensor_id: str,
    route: str,
    position: str,
    count: int,
    seq: int,
    timestamp: float,
    *,
    source: str = "live",
) -> SensorMessage:
    return SensorMessage(sensor_id, route, position, count, seq, timestamp, source)  # type: ignore[arg-type]


def _healthy_window(*, timestamp: float, start_seq: int = 1, count: int = 4) -> list[SensorMessage]:
    return [
        _message("A_entry", "A", "entry", count, start_seq, timestamp),
        _message("A_exit", "A", "exit", 0, start_seq, timestamp),
        _message("B_entry", "B", "entry", 0, start_seq, timestamp),
        _message("B_exit", "B", "exit", 0, start_seq, timestamp),
    ]


def _config(**overrides: object) -> EdgeConfig:
    defaults = {
        "routes": (
            RouteConfig("A", 3.0, 5.0, 240.0),
            RouteConfig("B", 4.0, 6.0, 360.0),
        ),
    }
    defaults.update(overrides)
    return EdgeConfig(**defaults)  # type: ignore[arg-type]


def test_network_has_one_od_and_configured_route_links() -> None:
    network = build_network(DEFAULT_CONFIG)

    assert set(network.nodes).issuperset({ORIGIN, DESTINATION})
    assert network.link_map["route_A"].length_km == DEFAULT_CONFIG.route("A").length_km
    assert (
        network.link_map["route_B"].capacity == DEFAULT_CONFIG.route("B").capacity_vehicles_per_hour
    )
    assert len(network.adj[ORIGIN]) == 2
    bound = run_frank_wolfe(network, {(ORIGIN, DESTINATION): 4.0}, mode="system_optimum")
    assert bound.lower_bound_tstt > 0.0
    assert bound.lower_bound_tstt <= bound.tstt


def test_simulator_is_seeded_and_labels_every_message() -> None:
    kwargs = {
        "start_timestamp": 100.0,
        "interval_seconds": 60.0,
        "vehicle_count": 8,
    }
    first = TrafficSimulator(DEFAULT_CONFIG, seed=7).generate_window(**kwargs)
    again = TrafficSimulator(DEFAULT_CONFIG, seed=7).generate_window(**kwargs)
    assert first == again
    assert {message.source for message in first} == {"simulated"}
    assert {message.sensor_id for message in first} == set(DEFAULT_CONFIG.expected_sensors)
    assert all(message.count >= 0 for message in first)
    assert all(message.timestamp <= max(item.timestamp for item in first) for message in first)


def test_fresh_simulator_heartbeat_keeps_older_vehicle_events_usable() -> None:
    messages = TrafficSimulator(DEFAULT_CONFIG, seed=7).generate_window(
        start_timestamp=100.0,
        interval_seconds=60.0,
        vehicle_count=8,
    )
    now = max(message.timestamp for message in messages)
    report = HealthChecker(DEFAULT_CONFIG).check(messages, now=now)

    assert report.healthy
    estimate = StateEstimator(DEFAULT_CONFIG).update(report.accepted_messages, now=now)
    assert estimate.label == "estimate"
    assert estimate.source_labels == ("simulated",)


def test_simulator_emits_exits_in_later_windows_for_travel_time_estimation() -> None:
    simulator = TrafficSimulator(DEFAULT_CONFIG, seed=7)
    checker = HealthChecker(DEFAULT_CONFIG)
    estimator = StateEstimator(DEFAULT_CONFIG)
    timestamp = 100.0
    estimate = None

    for window in range(12):
        messages = simulator.generate_window(
            start_timestamp=timestamp,
            interval_seconds=60.0,
            vehicle_count=2 if window == 0 else 0,
            route_shares={"A": 1.0, "B": 0.0},
        )
        timestamp += 60.0
        health = checker.check(messages, now=timestamp)
        assert health.healthy
        estimate = estimator.update(health.accepted_messages, now=timestamp)

    assert estimate is not None
    assert estimate.occupancy_vehicles["A"] == 0
    assert estimate.travel_time_min["A"] is not None
    assert estimate.source_labels == ("simulated",)


def test_estimator_reports_flow_occupancy_and_matched_travel_time_as_estimates() -> None:
    estimator = StateEstimator(DEFAULT_CONFIG)
    estimate = estimator.update(
        [
            _message("A_entry", "A", "entry", 2, 1, 100.0),
            _message("A_exit", "A", "exit", 1, 1, 160.0),
            _message("B_entry", "B", "entry", 0, 1, 160.0),
            _message("B_exit", "B", "exit", 0, 1, 160.0),
        ],
        now=160.0,
    )
    assert estimate.label == "estimate"
    assert estimate.flow_vehicles_per_hour["A"] == pytest.approx(120.0)
    assert estimate.occupancy_vehicles["A"] == 1
    assert estimate.travel_time_min["A"] == pytest.approx(1.0)


def test_health_checker_flags_missing_stale_duplicate_and_implausible() -> None:
    checker = HealthChecker(_config(stale_after_seconds=10.0))
    report = checker.check(
        [
            _message("A_entry", "A", "entry", 1, 1, 100.0),
            _message("A_entry", "A", "entry", 1, 1, 100.0),
            _message("A_exit", "A", "exit", 2, 1, 100.0),
            _message("B_entry", "B", "entry", 1, 1, 50.0),
        ],
        now=100.0,
    )
    codes = {issue.code for issue in report.issues}
    assert {"missing", "stale", "duplicate", "implausible"} <= codes
    assert report.healthy is False


def test_health_checker_rejects_malformed_timestamps_without_crashing() -> None:
    report = HealthChecker(DEFAULT_CONFIG).check(
        [
            _message("A_entry", "A", "entry", 1, 1, "invalid"),  # type: ignore[arg-type]
            _message("A_exit", "A", "exit", 0, 1, 100.0),
            _message("B_entry", "B", "entry", 0, 1, 100.0),
            _message("B_exit", "B", "exit", 0, 1, 100.0),
        ],
        now=100.0,
    )

    assert not report.healthy
    assert any(issue.code == "implausible" for issue in report.issues)


def test_gate_changes_route_when_all_conditions_pass_and_logs_inputs(tmp_path) -> None:
    config = _config(gap_threshold_pct=1000.0, hysteresis_margin_pct=1.0)
    gate = DecisionGate(
        config,
        audit_log_path=tmp_path / "decisions.jsonl",
        candidate_runner=lambda _config, _demand: CandidateOutcome("B", 4245.0, 1.0),
    )

    result = gate.decide(_healthy_window(timestamp=100.0, count=8), now=100.0)

    assert result.route == "B"
    assert result.outcome == "changed"
    assert result.record.gap_pct is not None
    assert result.record.inputs["messages"]
    saved = json.loads((tmp_path / "decisions.jsonl").read_text(encoding="utf-8"))
    assert saved["reason"] == result.reason
    assert saved["outcome"] == "changed"


def test_gate_uses_safe_default_for_unhealthy_data() -> None:
    gate = DecisionGate(
        _config(initial_route="B"),
        candidate_runner=lambda *_: pytest.fail("must not run"),
    )

    result = gate.decide([], now=100.0)

    assert result.route == "A"
    assert result.record.current_route == "B"
    assert result.record.resulting_route == "A"
    assert result.outcome == "safe_default"
    assert "unhealthy" in result.reason


def test_gate_holds_when_candidate_gap_exceeds_threshold() -> None:
    gate = DecisionGate(
        _config(gap_threshold_pct=0.0, hysteresis_margin_pct=0.0),
        candidate_runner=lambda _config, _demand: CandidateOutcome("B", 100000.0, 1.0),
    )

    result = gate.decide(_healthy_window(timestamp=100.0), now=100.0)

    assert result.route == "A"
    assert result.outcome == "hold"
    assert "gap" in result.reason


def test_gate_holds_when_improvement_is_below_hysteresis() -> None:
    config = _config(gap_threshold_pct=10000.0, hysteresis_margin_pct=1.0)
    gate = DecisionGate(
        config,
        candidate_runner=lambda _config, _demand: CandidateOutcome("B", 9000.0, 1.0),
    )

    result = gate.decide(_healthy_window(timestamp=100.0), now=100.0)

    assert result.outcome == "hold"
    assert "hysteresis" in result.reason


def test_gate_holds_until_minimum_hold_time_has_passed() -> None:
    config = _config(
        gap_threshold_pct=10000.0,
        hysteresis_margin_pct=0.0,
        minimum_hold_seconds=30.0,
    )
    gate = DecisionGate(
        config,
        candidate_runner=lambda _config, _demand: CandidateOutcome("B", 4245.0, 1.0),
    )
    gate._last_change_timestamp = 90.0

    result = gate.decide(_healthy_window(timestamp=100.0, count=8), now=100.0)

    assert result.route == "A"
    assert result.outcome == "hold"
    assert "hold time" in result.reason


def test_gate_holds_on_candidate_timeout() -> None:
    gate = DecisionGate(
        _config(),
        candidate_runner=lambda _config, _demand: CandidateOutcome(
            None, None, 100.0, "Candidate solver timed out."
        ),
    )

    result = gate.decide(_healthy_window(timestamp=100.0, count=8), now=100.0)

    assert result.route == "A"
    assert result.outcome == "hold"
    assert "timed out" in result.reason


def test_gate_accepts_exact_gap_hysteresis_and_hold_boundaries() -> None:
    base_config = _config()
    network = build_network(base_config)
    demand = 480.0
    lower_bound = run_frank_wolfe(
        network,
        {(ORIGIN, DESTINATION): demand},
        mode="system_optimum",
    ).lower_bound_tstt
    probe_gate = DecisionGate(base_config)
    current_tstt = probe_gate._route_tstt(
        TripRequest("aggregate-demand", ORIGIN, DESTINATION, demand=demand),
        "A",
    )
    improvement = (current_tstt - lower_bound) / current_tstt * 100.0
    config = _config(
        gap_threshold_pct=0.0,
        hysteresis_margin_pct=improvement,
        minimum_hold_seconds=10.0,
    )
    gate = DecisionGate(
        config,
        candidate_runner=lambda _config, _demand: CandidateOutcome("B", lower_bound, 0.0),
    )
    gate._last_change_timestamp = 90.0

    result = gate.decide(_healthy_window(timestamp=100.0, count=8), now=100.0)

    assert result.route == "B"
    assert result.record.gap_pct == pytest.approx(0.0)
    assert result.record.improvement_pct == pytest.approx(improvement)


def test_candidate_worker_enforces_the_configured_process_timeout() -> None:
    config = _config(candidate_timeout_seconds=0.000001)
    gate = DecisionGate(config)

    outcome = gate._run_candidate(config, 480.0)

    assert outcome.route is None
    assert outcome.failure_reason == "Candidate solver timed out."
