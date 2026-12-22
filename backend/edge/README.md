# Tabletop edge prototype — Phase 1

This package models two configurable parallel routes from one origin to one
destination. It reuses the backend `RoadNetwork` / `LinkData` graph types and
the existing Frank–Wolfe and classical GA solvers. Route parameters, sensor
health limits, solver budget, and decision thresholds live in `config.py`.

All generated sensor events use `source="simulated"`. The simulator advances
in time windows, emits a zero-count heartbeat for each sensor in every window,
and queues vehicle exits for later windows. No simulator reading is a live
measurement. Flow, occupancy, and matched sensor travel times are returned as
estimates.

From `backend/`, run the software-only tests with:

```powershell
python -m pytest tests/test_edge.py
```

`DecisionGate.decide(messages, now=...)` returns the sign route and keeps every
decision in `gate.records`. Pass `audit_log_path` to also append each decision
as a JSON Lines record. Unhealthy data forces the configured safe route;
otherwise a candidate must satisfy the configured Frank–Wolfe gap, hysteresis,
and minimum-hold checks. The candidate solver runs in a subprocess so timeout
enforcement can terminate the work rather than merely ignore its result.
