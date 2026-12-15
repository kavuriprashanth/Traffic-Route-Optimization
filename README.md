# Quantum-Inspired Intelligent Traffic Route Optimization

A map-first intelligent transportation platform combining real-world road routing (**Stadia Maps Valhalla** & **OpenStreetMap OSRM**) with **Bureau of Public Roads (BPR)** congestion modeling, **Quantum-Inspired Genetic Algorithm (QIGA)** multi-objective Pareto optimization, and comparative routing benchmarks (**Dijkstra**, **A\***, **Classical GA**, **QUBO Annealing**).

---

## Architecture

The system separates interactive GIS visualization from scientific routing and simulation:

1. **Frontend Client (`src/`)** — React 19 + Vite 8 + Leaflet 1.9 interactive dark traffic intelligence interface featuring floating route controls, collapsible route summary & mobile bottom sheet, live simulated traffic overlays, signal countdowns, GPS tracking, turn-by-turn navigation HUD, and research benchmark visualizations.
2. **Computational Routing Engine (`python_engine/`)** — FastAPI REST service implementing Dijkstra, A*, Classical GA, QUBO Simulated Quantum Annealing, Quantum-Inspired Genetic Algorithm (`qiga`), BPR traffic simulation, and feature-based travel time estimation (`ml/`).
3. **Database & Documentation (`database/`, `docs/`, `experiments/`)** — Spatial storage architecture documentation (`PostgreSQL + PostGIS`), algorithm math formulations, and reproducible benchmark runner (`experiments/benchmark.py`).

---

## Technology Stack

- **Frontend:** React 19, Vite 8, Leaflet 1.9, Lucide React, Canvas Confetti
- **Backend:** Python 3.14, FastAPI, Uvicorn, Pydantic
- **Routing & Geocoding:** Stadia Maps Valhalla API (primary), OpenStreetMap OSRM (fallback), Photon & Nominatim India geocoding
- **Traffic & Optimization Models:** BPR Link Latency ($t_e = t_0 [1 + \alpha(V/C)^\beta]$), Q-bit Rotation Gate QIGA, QUBO Transverse-Field Annealing, Vehicle-specific fuel & $\text{CO}_2$ factors (`Car`, `Bike`, `Heavy Vehicle`)

---

## Features

- **Map-First Route Optimization:** Interactive Leaflet map with Road Network and Simulated Traffic layer toggles, dark/OSM basemap switcher, pick-on-map origin/destination, and live GPS tracking.
- **Multi-Objective Pareto Routing:** Tune weights for Travel Time, Congestion, Distance, Fuel, and Emissions (`Balanced`, `Fastest`, `Eco` presets or custom sliders).
- **Vehicle-Specific Dynamics:** Distinct speed, congestion-agility, fuel consumption, and emission profiles for `Car`, `Bike`, and `Heavy Vehicle`.
- **Route & Algorithm Comparison:** Live session route comparison matrix (`ETA`, `Distance`, `Peak V/C`, `Fuel`, `CO₂`, `Score`) with Pareto scatter plot and CSV export.
- **Benchmark Arena:** Interactive simulation on 12-Node Freight Corridor and 24-Node Sioux Falls networks with incident injection, Q-bit phase visualizer, and convergence curves.
- **Additional Modules:** `Overview`, `Live Traffic`, `Incidents`, `Traffic Prediction`, `Road Network`, `Analytics`, `Math & Theory`, and `System Info`.

---

## Project Structure

```text
Traffic-Route-Optimization/
├── .env.example                 # Safe environment variable template
├── index.html                   # App shell & typography
├── package.json                 # Frontend dependencies & scripts
├── vite.config.ts               # Vite dev/build config
├── python_engine/
│   ├── api/main.py              # FastAPI REST endpoints
│   ├── algorithms/              # Dijkstra, A*, QIGA modules
│   ├── graph/                   # OSM/GeoJSON graph builder
│   ├── ml/                      # Travel time feature & prediction modules
│   ├── traffic/                 # BPR latency & TrafficSimulator
│   ├── tests/                   # Unit & API tests
│   └── requirements.txt         # Python runtime & test dependencies
├── src/
│   ├── components/              # Layout, Map, Navigation, RouteSearch, RouteResults, Traffic, Charts
│   ├── data/static/             # Curated India & Hyderabad road/node datasets
│   ├── hooks/                   # GPS geolocation tracker hook
│   ├── models/                  # Route, road, traffic, algorithm models
│   ├── pages/                   # RouteOptimization, AlgorithmComparison, BenchmarkArena, MathTheory, etc.
│   ├── services/                # Routing, geocoding, traffic, signals, navigation, API client
│   └── styles/redesign.css      # Map-first dark interface & responsive styles
├── database/                    # Spatial storage schema documentation
├── docs/                        # Architecture, API, algorithm & research docs
└── experiments/                 # CLI benchmark scripts & results
```

---

## Installation & Environment Setup

### 1. Environment Configuration
Copy `.env.example` to `.env` in the repository root and customize values if needed:

```bash
cp .env.example .env
```

Key variables:
- `VITE_API_BASE_URL=http://localhost:8000`
- `VITE_OSRM_API_URL=https://router.project-osrm.org`
- `VITE_NOMINATIM_API_URL=https://nominatim.openstreetmap.org`
- `VITE_STADIA_API_KEY=` *(optional; if omitted or keyless fails, routing falls back to OSRM automatically)*
- `ALLOWED_ORIGINS=http://localhost:5173,http://127.0.0.1:5173`

### 2. Frontend Setup
```bash
npm install
```

### 3. Backend Setup
```bash
cd python_engine
python -m venv .venv
# Windows:
.venv\Scripts\activate
# Linux/macOS:
# source .venv/bin/activate
pip install -r requirements.txt
```

---

## Running Locally

### Start Python FastAPI Backend (Port `8000`)
```bash
cd python_engine
.venv\Scripts\python -m uvicorn api.main:app --host 0.0.0.0 --port 8000
```
API docs are available at `http://localhost:8000/docs`.

### Start Vite React Frontend (Port `5173`)
```bash
npm run dev
```
Open `http://localhost:5173/` in your browser.

---

## Database & ML Notes

- **Spatial Database:** `database/README.md` documents the planned PostgreSQL/PostGIS (`SRID 4326`) schema; the current FastAPI service operates with in-memory Sioux Falls & OSM graph loaders without requiring a running PostgreSQL instance.
- **ML Traffic Prediction:** `python_engine/ml/predict.py` currently uses deterministic peak-hour and weather scaling over BPR free-flow travel times; `python_engine/ml/train.py` is a training pipeline placeholder.
- **Simulated Traffic Notice:** Traffic volumes, signal phase countdowns, and congestion colors are simulated via BPR modeling and clearly marked `SIMULATED` in the UI.

---

## API Documentation

| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `GET` | `/health` | Returns service health and Sioux Falls network counts |
| `GET` | `/traffic/network` | Returns simulated link flows, V/C ratios, and active incidents |
| `POST` | `/routes/optimize` | Optimizes route for `QGA`, `QUBO`, `CGA`, `DIJKSTRA`, `ASTAR`, or `ALL` |
| `POST` | `/incidents/toggle` | Injects or clears an incident capacity penalty on a link |
| `POST` | `/ml/predict` | Estimates travel time, speed, and congestion index |
| `POST` | `/benchmark/run` | Runs multi-vehicle benchmark across Dijkstra, CGA, QUBO, and QGA |

---

## Testing & Verification

### Frontend Checks
```bash
npx tsc --noEmit
npm run lint
npm run build
```

### Backend Tests
```bash
cd python_engine
.venv\Scripts\python -m pytest tests
```

### Experimental Benchmark CLI
```bash
python experiments/benchmark.py
```
