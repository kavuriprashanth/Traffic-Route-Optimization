# Meridian

A minimal, reproducible **route decision-support platform and traffic optimization algorithm lab** built on **one shared directed road graph**.

- **Navigate (`Overview`, `Route Planner`, `Traffic Intelligence`):** real road geometry via a server-side routing proxy (Valhalla → Stadia fallback → OSRM fallback → local Hyderabad OSMnx graph fallback), vehicle modes (`car`, `motorcycle`, `truck`) plus Valhalla pedestrian routing (`walk`), segment-level simulated BPR congestion, active incidents, GPS progress, and turn-by-turn navigation. Walking ETA does not include simulated vehicle traffic delay; walk routes require a Valhalla provider and never fall back to driving-only routers or the vehicle graph.
- **Lab (`Algorithm Comparison`, `Benchmark Arena`, `Analytics`):** reproducible Python solvers (`Dijkstra`, `A*`, `Classical GA`, `QIGA`, `QUBO` simulated annealing) benchmarked against a certified **Frank-Wolfe System Optimum (SO) lower bound**, with ±95% Student-t CIs, QUBO dimensions, SQLite run history, and JSON/CSV exports.

---

## Non-Negotiable Honesty Disclosures

1. **Simulated traffic:** All congestion levels, 24 h curves, delays, and CO₂ estimates are **simulated** using the Bureau of Public Roads (BPR) model unless a real feed is connected. Never live traffic.
2. **Classical CPU execution:** `QIGA` and `QUBO` are **quantum-inspired classical algorithms** run on a normal CPU. No quantum hardware is used.
3. **Schematic vs Geographic graphs:** Official TNTP Sioux Falls (`24` nodes, `76` links, OD sum `360,600.0`) is tagged `coordinate_system = "schematic"` and rendered strictly as an SVG diagram — never on a Leaflet street map.
4. **Data provenance & real benchmarks:** See [docs/research/README.md](docs/research/README.md) and the pre-rebuild baseline at [docs/legacy/README.md](docs/legacy/README.md).

---

## Documentation (Viva-Ready)

- [System Architecture Diagram](docs/architecture/README.md)
- [Algorithms, BPR Formula, Lower Bound & Worked Diamond Example](docs/algorithms/README.md)
- [REST API v1 Reference](docs/api/README.md)
- [Simulated vs Real Data Table & Benchmark Results](docs/research/README.md)
- [How to Explain This Project (Viva Q&A)](docs/viva-qa.md)
- [5-Minute Demo Script](docs/demo-script.md)
- [Design Specification](docs/design-spec.md)

---

## Local Development

```bash
# 1. Backend (Python 3.12+)
pip install -r backend/requirements.txt
uvicorn app.main:app --app-dir backend --reload --port 8000

# 2. Frontend (React 19 + JS/JSX + Vite + Tailwind v4)
npm ci
npm run dev
```

Open `http://localhost:5173`. Vite proxies `/api` requests to `http://127.0.0.1:8000`. OpenAPI docs are available at `http://127.0.0.1:8000/docs`.

### Running Checks

```bash
# Frontend
npm run lint
npm test
npm run build

# Backend
cd backend
ruff check app graph solvers tests
pytest tests
python -m solvers.cli_benchmark
```

### Docker Compose

```bash
# Standard demo stack (frontend + FastAPI backend, SQLite persistence)
docker compose up --build

# Optional self-hosted Valhalla profile (~1 GB RAM minimum for regional tiles)
docker compose --profile valhalla up --build
```

---

## Deployment

### Frontend → Vercel
1. Import the repository into Vercel (`vercel.json` is preconfigured for Vite SPA routing).
2. Set `VITE_API_BASE_URL` to your deployed backend URL (e.g. `https://meridian-api.onrender.com`).
3. **Never** put `STADIA_API_KEY` or any secret in `VITE_*` variables.

### Backend → Render or Fly.io
- **Render:** Connect the repo using [render.yaml](render.yaml) (Docker runtime using `backend/Dockerfile`, health check `/api/v1/health`).
- **Fly.io:** Deploy using [backend/fly.toml](backend/fly.toml):
  ```bash
  fly deploy --config backend/fly.toml backend
  ```
- **Required / optional backend environment variables:**
  - `ALLOWED_ORIGINS`: comma-separated frontend URLs (e.g. `https://your-app.vercel.app`)
  - `VALHALLA_URL`: optional self-hosted Valhalla base URL
  - `STADIA_API_KEY`: optional Stadia Maps Valhalla API key (server-side only)
  - `OSRM_URL`: defaults to `https://router.project-osrm.org`
  - `NOMINATIM_URL`: defaults to `https://nominatim.openstreetmap.org`
  - `NOMINATIM_USER_AGENT`: descriptive contactable User-Agent for Nominatim

> **Demo fallback & RAM note:** Self-hosted Valhalla requires roughly **1 GB RAM** (plus regional OSM tile build time). On 512 MB / free-tier API instances, omit `VALHALLA_URL`: Meridian automatically falls back to `STADIA_API_KEY` (if configured), then `OSRM_URL`, and finally its built-in precompiled **Hyderabad OSMnx graph** (`0.57 MB` gzipped) so demos always remain functional offline.

---

## AI Assistance Disclosure

Portions of this rebuild on branch `rebuild/meridian` — including frontend component scaffolding, Tailwind v4 styling, FastAPI proxy/schema boilerplate, solver module structuring, automated unit/API tests, CI configuration, and documentation drafts — were authored with AI coding assistant support and verified against real `oxlint`, `ruff`, `node --test`, `pytest`, `vite build`, and live solver benchmark runs.
