# Data Provenance, Real Benchmark Results & Limitations

## Simulated vs Real Data

| Layer | Real or Simulated? | Source / Detail |
| :--- | :--- | :--- |
| Sioux Falls road topology & OD demand | **Real public benchmark** | `bstabler/TransportationNetworks` (`24` nodes, `76` directed links, per-link `b`/`power`, OD sum `360,600.0`). Coordinates flagged `schematic` (not plotted on Leaflet). |
| Hyderabad road intersections & geometry | **Real OSM extract** | Extracted offline via OSMnx (`© OpenStreetMap contributors`, ODbL) — `5,493` nodes, `10,712` directed edges (`3,948` curved), `0.57 MB` gzipped. |
| Road-by-road route geometry | **Real external engine (or OSMnx fallback)** | Backend proxy: Valhalla → Stadia Valhalla → OSRM → local Hyderabad OSMnx graph fallback. |
| Geocoding | **Real hubs + Nominatim** | 16 Hyderabad landmark coordinates + cached 1 req/s Nominatim proxy. |
| Hyderabad hourly link capacities | **Simulated heuristic** | Highway class × inferred directional lane count (OSM rarely publishes measured saturation flows). |
| Traffic flows, congestion & 24 h curve | **Simulated (BPR)** | Deterministic bimodal diurnal demand curve (`09:00` and `17:30` peaks) + weather & incident capacity multipliers. **Never live traffic.** |
| CO₂ emissions | **Simulated estimate** | Fixed illustrative factors (`car 0.12`, `motorcycle 0.065`, `truck 0.38 kg/veh-km`). |
| QIGA & QUBO execution | **Classical CPU** | Quantum-inspired mathematical algorithms run on standard CPU (`execution_mode = "classical_cpu"`). No quantum hardware. |
| Run history & analytics | **Real stored outputs** | SQLite rows saved from actual API route/benchmark executions. |

## Pre-Rebuild Baseline vs Rebuilt Phase 2 Results

See [docs/legacy/README.md](../legacy/README.md) for the pre-rebuild baseline (`68`-link incorrect Sioux Falls network, unseeded metaheuristics losing 2.5×–2.9× to Dijkstra).

Rebuilt Phase 2 real measurements (`python -m solvers.cli_benchmark`, `seed=42`, real TNTP Sioux Falls & Hyderabad OSMnx graph):

### Full Sioux Falls TNTP (`360,600.0` total demand)
- `FW-SO`: `TSTT = 7,210,817.69`, certified `LB = 7,182,422.66`, `rel_gap = 0.00138`, `max_vc = 2.57`, `716.66 ms`
- `FW-UE`: `TSTT = 7,477,689.25`, `rel_gap = 0.00062`, `max_vc = 2.56`, `704.87 ms`

### Fleet Scenarios (gap vs certified `FW-SO` lower bound)

| Scenario | Bound LB | Dijkstra / A* | Classical GA | QIGA (CPU) | QUBO SA (CPU) | QUBO size |
| :--- | ---: | ---: | ---: | ---: | ---: | :--- |
| SF Light (`30×1,000`) | `172,219.8` | `176,005.4` (`+2.20%`) | `172,423.9` (`+0.12%`) | **`172,377.2` (`+0.09%`)** | `172,423.9` (`+0.12%`) | `120` vars, `1,331` quad |
| SF Moderate (`40×2,500`) | `770,425.1` | `8,698,079.8` (`+1029.00%`) | **`850,855.3` (`+10.44%`)** | `926,829.5` (`+20.30%`) | `1,119,717.4` (`+45.34%`) | `160` vars, `2,301` quad |
| SF Heavy (`40×4,000`) | `1,688,446.9` | `86,229,951.5` (`+5007.06%`) | **`2,424,030.0` (`+43.57%`)** | `2,991,851.0` (`+77.20%`) | `4,164,874.2` (`+146.67%`) | `160` vars, `2,301` quad |
| Hyderabad (`16×800`, `k=3`) | `253,320.3` | `722,954.2` (`+185.39%`) | `636,150.6` (`+151.13%`) | `636,195.3` (`+151.14%`) | **`636,099.8` (`+151.10%`)** | `48` vars, `516` quad |

## Known Limitations & Planned Work

- **No live traffic feed:** Congestion is simulated with BPR; connecting a real-time probe/loop-detector feed is future work.
- **No trained ML traffic predictor:** The legacy stub `ml/train.py` was removed rather than pretending a heuristic was machine learning.
- **Hyderabad candidate diversity in Lab:** With `k=3` Yen paths on a dense street graph, minor slip-road detours can share the main arterial corridor, leaving a `~151%` gap to continuous `FW-SO`. Higher `k` or edge-disjoint candidate generation is planned.
- **`tank_bund` hub snap distance:** Snaps at `1,003.3 m` because its landmark pin sits on the Hussain Sagar causeway between simplified intersection nodes (other 15 hubs snap within `26.6–410.0 m`).
- **Database persistence:** Uses SQLite for simplicity; PostgreSQL + PostGIS is planned only if multi-user/spatial persistence is needed.
- **npm audit:** `npm install` reported 2 transitive advisories (1 high, 1 critical) to review before public production launch.
