# Quantum-Inspired Intelligent Traffic Route Optimization

A map-first intelligent transportation dashboard and multi-objective routing research platform. It separates **real-world road-geometry routing across India** (Stadia Maps Valhalla & OpenStreetMap OSRM) from an **experimental graph-optimization and traffic-simulation engine** running on the 24-node Sioux Falls network (Dijkstra, A*, Classical GA, QUBO Transverse-Field Annealing, and weighted multi-objective Quantum-Inspired Genetic Algorithm).

---

## Problem Statement

Urban road navigation typically optimizes a single shortest free-flow metric per driver, causing uncoordinated route convergence on arterial bottlenecks, elevated queue delays, excess fuel burn, and higher $\text{CO}_2$ emissions. This platform explores multi-objective route evaluation (travel time, congestion $V/C$, distance, fuel, emissions) alongside classical and quantum-inspired metaheuristics under simulated Bureau of Public Roads (BPR) latency conditions.

---

## System Architecture

```mermaid
flowchart LR
  UI["React 19 + Vite 8 + Leaflet 1.9 Client"] -->|"India Geocoding"| GEO["Static Hubs -> Photon -> Nominatim"]
  UI -->|"Road Geometry Routing"| EXT["Stadia Maps Valhalla -> OSRM Fallback"]
  UI -->|"Client BPR Simulation"| HYD["Hyderabad Corridor Overlay & Signal Simulator"]
  UI -->|"Benchmark & Estimator REST Calls"| API["FastAPI Engine (:8000)"]
  API -->|"Shortest Path & Metaheuristics"| ALG["Dijkstra / A* / CGA / QIGA / QUBO (Sioux Falls 24-Node, 68-Link)"]
  API -->|"Simulated Flow"| SIM["TrafficSimulator + BPR Model"]
  API -->|"Heuristic Estimate"| EST["Deterministic Peak/Weather Estimator"]
  DB[("PostgreSQL + PostGIS Schema (Planned)")] -.->|"001_init.sql DDL"| API
```

### Capability Classification

| Layer | Status | What Actually Runs |
| :--- | :--- | :--- |
| **Road Geometry Routing** | Implemented (External APIs) | Stadia Maps Valhalla primary routing with automatic OpenStreetMap OSRM fallback across India |
| **Geocoding** | Implemented (Hybrid Static + External APIs) | Instant India hub lookup + Photon + Nominatim (`countrycodes=in`) |
| **Graph Optimization Engine** | Implemented (In-Memory Benchmark Graph) | FastAPI REST service solving on the 24-node, 68-link Sioux Falls network (`Dijkstra`, `A*`, `CGA`, `QUBO`, `QGA`) |
| **Traffic Flow & Signals** | Simulated | Client-side `TrafficService` (`HYDERABAD_ROAD_EDGES`) & backend `TrafficSimulator` using BPR latency scaling |
| **Travel-Time Estimation** | Deterministic Heuristic | `python_engine/ml/predict.py` applies peak-hour & weather scaling over BPR free-flow times (`train.py` is a stub; no trained ML model) |
| **Quantum Algorithms** | Quantum-Inspired Classical | Classical CPU Q-bit rotation (`QGA`) and classical simulated annealing (`QUBO`); **not** quantum hardware execution |
| **Spatial Persistence** | Planned Infrastructure | `database/schema/001_init.sql` defines planned PostGIS tables; runtime API runs in-memory without database persistence |

---

## Technology Stack

- **Frontend:** React 19, TypeScript & JavaScript, Vite 8, Leaflet 1.9, Lucide React, Canvas Confetti, Oxlint
- **Backend:** Python 3.14, FastAPI, Uvicorn, Pydantic v2
- **Testing:** `pytest` + `fastapi.testclient`, Node built-in `node --test`, `tsc --noEmit`
- **External Routing & Geocoding:** Stadia Maps Valhalla API, OpenStreetMap OSRM, Photon, Nominatim

---

## Frontend Architecture (`src/`)

- **Pages (`src/pages/`):**
  - `RouteOptimization.tsx`: Map-first Leaflet workspace with floating origin/destination search, swap controls, `Car`/`Bike`/`Heavy Vehicle` mode selector, collapsible recommended route summary panel, mobile bottom sheet, turn-by-turn navigation HUD, and GPS tracking (`useGpsTracker.ts`).
  - `AlgorithmComparison.tsx`: Displays active session road-route metrics alongside live FastAPI `/benchmark/run` results and theoretical algorithm reference specs.
  - `BenchmarkArena.tsx`: Client-side interactive multi-vehicle simulation across Sioux Falls (24-node) and 12-Node Freight networks with incident toggling, convergence charts, and Q-bit state visualization.
  - `Analytics.tsx`: Combines active routed session metrics, simulated corridor BPR summaries, and live FastAPI benchmark data.
  - `TrafficPrediction.tsx`: Interactive UI wired to FastAPI `POST /ml/predict`, explicitly labeled as a deterministic heuristic estimator.
  - `Overview.tsx`, `LiveTraffic.tsx`, `Incidents.tsx`, `RoadNetwork.tsx`, `MathTheory.tsx`, `SystemInformation.tsx`.
- **Services (`src/services/`):** `routing.ts`, `geocoding.ts`, `traffic.ts`, `trafficSignals.ts`, `navigation.ts`, `api.ts`.

- **API Client (`src/services/api.ts`):** Typed `ApiCallResult<T>` error taxonomy distinguishing `invalid_input`, `no_route`, `timeout`, `network_failure`, `provider_failure`, and `backend_exception`.

---

## Backend Architecture (`python_engine/`)

- **`api/main.py`:** Concurrent-safe FastAPI service using micro-locked immutable snapshots (`_snapshot_network()`) so independent route and benchmark requests execute without blocking each other or `/health`. Validates inputs with Pydantic and returns structured HTTP `400`/`404`/`422`/`500` errors.
- **`traffic_network.py`:** Sioux Falls 24-node, 68-directed-link network with explicit `assignment_interval_hours` flow-rate conversion ($q = N / \Delta t$), weather scaling, incident capacity multipliers, BPR latency evaluation, and loop-free candidate enumeration.
- **`algorithms/`:** Modular `dijkstra.py`, `astar.py`, and weighted multi-objective `qiga/` (`qiga.py`, `fitness.py`, `qbit.py`, seeded `mutation.py`).
- **`qga.py`:** Fleet route-candidate assignment using Q-bit angle sampling. Its scalar fitness is TSTT plus a fixed penalty per severe bottleneck; it supports a reproducible `seed` and returns per-generation fitness history.
- **`qubo_annealing.py`, `classical_ga.py`:** Fleet-level assignment solvers. QUBO matrix validation (`validate_qubo_matrix`, `evaluate_qubo_binary`, `build_link_qubo_matrix`) belongs to the QUBO implementation; route/error handling varies by solver.
- **`ml/`:** `features.py`, deterministic `predict.py`, and stub `train.py`.

---

## Algorithm Overview

- **Dijkstra (`dijkstra.py`):** Min-heap single-source shortest path with validation against empty graphs, missing nodes, and negative weights.
- **A\* Search (`astar.py`):** Priority-queue heuristic search using admissible heuristics aligned to edge cost units (geographic km or free-flow minutes, defaulting to exact `0.0` heuristic on abstract graphs). Matches Dijkstra optimal cost on non-negative weights.
- **Classical GA (`classical_ga.py`):** Integer chromosome route selection with tournament selection, crossover, and mutation.
- **Weighted Quantum-Inspired GA (`algorithms/qiga/`):** Classical evolutionary search encoding candidate routes via Q-bit probability amplitudes ($|\psi\rangle = \cos\theta|0\rangle + \sin\theta|1\rangle$), rotation gate updates, and seeded mutation evaluated against a candidate-normalized **weighted linear scalar objective** (travel time, max $V/C$, distance, fuel, $\text{CO}_2$, bottlenecks) — documented transparently as weighted multi-objective optimization rather than non-dominated Pareto sorting.
- **Fleet QGA (`qga.py`):** A separate fleet route-candidate solver that samples each trip's candidate using $\sin^2(\theta)$ probabilities and minimizes TSTT plus a fixed severe-bottleneck penalty. It guides angle updates with the best assignment found so far and records best/average fitness by generation; it does not use the weighted objective from `algorithms/qiga/`.
- **Simulated Quantum Annealing / QUBO (`qubo_annealing.py`):** Classical Metropolis/transverse-field cooling schedule minimizing Total System Travel Time plus interval-normalized quadratic link-capacity overflow penalties ($\max(0, V_e/\Delta t - C_e)^2$), with $N \times N$ matrix validation helpers.

> **Benchmark & PoA Honesty Note:** Analytics report direct **Benchmark Total Travel Time Comparisons** (`TSTT Ratio`), not formal Wardrop Price of Anarchy (UE vs. SO equilibrium is not iterated). Depending on fleet load and candidate path depth ($k = 4$), greedy Dijkstra can outperform stochastic metaheuristics; raw measured results are displayed without artificial scaling.

---

## Traffic Simulation & Estimation Methodology

- **BPR Congestion Formula:** $t_e(V_e) = t_{0,e} \cdot \left[1 + 0.15 \left(\frac{V_e}{C_{e,\text{eff}}}\right)^4\right]$, where $C_{e,\text{eff}}$ incorporates simulated weather scaling and incident capacity multipliers.
- **Travel-Time Estimation (`/ml/predict`):** Applies peak-hour multipliers (morning `08:00–10:30` and evening `17:00–20:00` at `1.65x`, midday `11:00–16:00` at `1.20x`) and `1 / weather_factor` scaling to free-flow duration, returning `estimation_method: "deterministic_bpr_peak_heuristic"`. No historical training dataset or fitted ML artifact is loaded.

---

## Installation & Environment Setup

### 1. Configure Environment Variables
```bash
cp .env.example .env
```

Variables in `.env.example`:
- `VITE_API_BASE_URL=http://localhost:8000`
- `VITE_OSRM_API_URL=https://router.project-osrm.org`
- `VITE_NOMINATIM_API_URL=https://nominatim.openstreetmap.org`
- `VITE_STADIA_API_KEY=` *(leave empty on localhost to rely on keyless Stadia dev mode or automatic OSRM fallback)*
- `ALLOWED_ORIGINS=http://localhost:5173,http://127.0.0.1:5173`
- `POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_DB`, `DATABASE_URL` *(used only by planned PostGIS Docker container)*

> **Security Note:** Never store private server secrets in `VITE_*` variables because Vite bundles them into browser JavaScript.

### 2. Install Frontend Dependencies
```bash
npm install
```

### 3. Install Backend Dependencies
```bash
cd python_engine
python -m venv .venv
# Windows:
.venv\Scripts\activate
# macOS / Linux:
# source .venv/bin/activate
pip install -r requirements.txt
```

---

## Running Locally

### Start Python FastAPI Backend (`http://localhost:8000`)
```bash
cd python_engine
.venv\Scripts\python -m uvicorn api.main:app --host 0.0.0.0 --port 8000
```
Interactive OpenAPI docs: `http://localhost:8000/docs`

### Start React Vite Frontend (`http://localhost:5173`)
```bash
npm run dev
```

### Docker Compose (Configuration Authored — Container Runtime Unverified Without Local Docker)
`docker-compose.yml`, `Dockerfile.frontend`, `python_engine/Dockerfile`, and `database/schema/001_init.sql` are configured with health checks and parameterized database credentials:
```bash
docker compose up --build
```
*(In containerized environments without Docker Desktop installed on the host, build/start verification must be performed where a Docker daemon is available.)*

---

## API Endpoints

| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `GET` | `/` | Service metadata and endpoint list |
| `GET` | `/health` | Network readiness (`nodes_count`, `links_count`) |
| `GET` | `/traffic/network` | Simulated Sioux Falls topology, link flows, and active incidents |
| `POST` | `/routes/optimize` | Graph path optimization (`QGA`, `QUBO`, `CGA`, `DIJKSTRA`, `ASTAR`, `ALL`) with explicit `400`/`422` validation |
| `POST` | `/incidents/toggle` | Injects or clears capacity bottleneck on a validated `link_id` (`404` if missing) |
| `POST` | `/benchmark/run` | Evaluates `DIJKSTRA`, `CGA`, `QUBO`, and `QGA` on shared network & trips |
| `POST` | `/ml/predict` | Deterministic peak-hour & weather travel-time estimator (`422` on invalid bounds) |

---

## Testing & Verification

```bash
# TypeScript typecheck, lint, unit/API client tests (5 tests), and production bundle
npx tsc --noEmit
npm run lint
npm test
npm run build

# Python algorithm, QUBO matrix/unit, BPR, concurrency & API suite (13 tests)
cd python_engine
.venv\Scripts\python -m compileall -q . -x '\.venv'
.venv\Scripts\python -m pytest tests -v

# Standalone CLI benchmarks
.venv\Scripts\python benchmark.py
cd ..
python_engine\.venv\Scripts\python experiments\benchmark.py
```

---

## Known Limitations & Future Improvements

### Limitations
1. **Separate Pipelines:** Road-following navigation uses Stadia Maps Valhalla / OSRM over external India street geometry, whereas FastAPI graph solvers run on the canonical 24-node Sioux Falls benchmark topology (coordinates are not mapped onto Sioux Falls nodes).
2. **Simulated Congestion & Signals:** Real-time traffic feeds and live signal controller telemetry are not connected; edge congestion, rain/storm impacts, and signal countdowns are BPR simulations.
3. **Vehicle Mode Modeling on OSRM Fallback:** When Stadia Maps is unavailable and routing falls back to public OSRM `driving`, `Bike` and `Heavy Vehicle` ETA/emissions reflect physical post-processing dynamics rather than vehicle-restricted OSRM turn graphs.
4. **No Trained ML or Active DB Persistence:** `/ml/predict` uses deterministic rules, and PostgreSQL/PostGIS tables (`001_init.sql`) are not yet connected to FastAPI ORM/SQL drivers.

### Future Improvements
- Load city-scale OpenStreetMap road graphs via `python_engine/graph/build_graph.py` into FastAPI and PostGIS for unified real-map QIGA/QUBO routing.
- Train and evaluate regression/gradient-boosted models (MAE, RMSE, $R^2$) inside `python_engine/ml/train.py` against historical corridor telemetry.
- Add end-to-end Playwright UI specs to CI.
