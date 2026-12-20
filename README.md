# Meridian

A route decision-support platform and reproducible traffic optimization algorithm lab on one shared road graph (**rebuild in progress on branch `rebuild/meridian`**).

- **Navigate:** Real road geometry via a backend proxy (Valhalla / Stadia fallback / OSRM fallback) with segment-level simulated congestion.
- **Lab:** Reproducible algorithm experiments (`Dijkstra`, `A*`, `Classical GA`, `QIGA`, `QUBO` simulated annealing) benchmarked against a Frank-Wolfe reference bound.

## Honesty Disclosures

- **Traffic is simulated** using the Bureau of Public Roads (BPR) model unless a real feed is connected. It is never live traffic.
- **QIGA and QUBO run classically on a CPU.** No quantum hardware is used.
- **Pre-rebuild baseline:** See [docs/legacy/README.md](docs/legacy/README.md) and [docs/legacy/benchmark_results_original.json](docs/legacy/benchmark_results_original.json).
- **Design spec:** See [docs/design-spec.md](docs/design-spec.md).

## Current Rebuild Status

- **Phase 0 (Complete):** JavaScript-only React 19 + Vite + Tailwind v4 (`@tailwindcss/vite`) + React Router shell, `backend/` FastAPI skeleton, backend-only API keys, unused database container removed, `oxlint`/`ruff`/`pytest`/CI workflow configured.
- **Phases 1–7:** Data layer (Phase 1), solver core (Phase 2), API v1 & routing proxy (Phase 3), UI pages (Phases 4–6), docs & deployment (Phase 7).

## Local Development

```bash
# Frontend
npm ci
npm run lint
npm test
npm run build
npm run dev

# Backend (Python 3.12+)
pip install -r backend/requirements.txt
ruff check backend/app backend/graph backend/solvers backend/tests
pytest backend/tests
uvicorn app.main:app --app-dir backend --reload --port 8000
```
