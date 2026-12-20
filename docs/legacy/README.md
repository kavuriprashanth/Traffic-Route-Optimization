# Legacy Pre-Rebuild Baseline

- **File:** [benchmark_results_original.json](./benchmark_results_original.json)
- **Origin:** Copied verbatim from `experiments/benchmark_results.json` on `main` (commit `c5a63c1`) prior to the Meridian rebuild on branch `rebuild/meridian`.
- **Network used:** The pre-rebuild hardcoded 24-node, 68-directed-link network in `python_engine/traffic_network.py` (capacities `35–60`, no coordinates, missing 6 canonical Sioux Falls links and containing 2 invented links).

## Summary of Baseline Issues

| Fleet load | Solver | TSTT | Max V/C | Severe bottlenecks | Runtime (ms) |
| ---: | :--- | ---: | ---: | ---: | ---: |
| 30 | DIJKSTRA | 474.0 | 0.20 | 0 | 1.1 |
| 30 | QUBO | 1181.5 | 0.36 | 0 | 126.9 |
| 30 | CGA | 1225.3 | 0.28 | 0 | 69.4 |
| 30 | QGA | 1260.3 | 0.29 | 0 | 92.6 |
| 75 | DIJKSTRA | 1212.8 | 0.45 | 0 | 1.0 |
| 75 | QUBO | 2979.6 | 0.82 | 0 | 413.5 |
| 75 | CGA | 3238.1 | 0.80 | 0 | 81.6 |
| 75 | QGA | 3230.4 | 0.83 | 0 | 171.1 |
| 130 | DIJKSTRA | 2264.1 | 0.80 | 0 | 4.1 |
| 130 | QUBO | 5974.2 | 2.00 | 3 | 941.6 |
| 130 | CGA | 6550.8 | 2.00 | 6 | 117.2 |
| 130 | QGA | 6635.5 | 2.00 | 7 | 275.9 |

All three metaheuristics (`CGA`, `QGA`, `QUBO`) performed roughly 2.5x–2.9x worse than Dijkstra on TSTT and hit severe bottlenecks (`max_vc = 2.0`) at 130 vehicles, likely due to uniform initial probabilities over `k=4` candidate paths without shortest-path seeding. This artifact is preserved strictly for honest before/after comparison after Phase 2.
