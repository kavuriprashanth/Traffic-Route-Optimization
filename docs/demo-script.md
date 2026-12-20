# Meridian 5-Minute Demo Script

## Start Locally

```bash
# Terminal 1 — Backend API
cd backend
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000

# Terminal 2 — Frontend (proxies /api -> 127.0.0.1:8000)
npm ci
npm run dev
```

Open `http://localhost:5173`. (Optional OpenAPI docs: `http://127.0.0.1:8000/docs`.)

## Walkthrough

1. **Overview (`/` — 45 s)**
   - Point out the `Simulated BPR model — not a live feed` badge and sidebar footer.
   - Show the 4 live API KPI cards, Hyderabad arterial preview map, 24 h simulated congestion curve, and traffic-condition split.

2. **Traffic Intelligence (`/traffic` — 60 s)**
   - Drag **Time of day** from `02:00` to `17:30` and switch **Weather** from `Clear` to `Heavy rain`; watch V/C bands, 24 h curve marker, and `Road conditions` table recompute live.
   - Click any red/orange road segment on the map, set remaining capacity to `30%`, and click **Add incident**. Note the `!` marker appears immediately.

3. **Route Planner (`/planner` — 60 s)**
   - Keep **Gachibowli → Secunderabad**, toggle **Truck** / **Car**, and click **Find routes** (check **Use local Hyderabad graph only** if presenting offline).
   - Point out the data-source label on each route (`osrm_public` or `hyderabad_osmnx_graph`), click an alternative grey route, toggle **BPR colors**, and open **Turn-by-turn directions**.
   - Show the incident `!` marker created in Traffic Intelligence sitting on the shared graph.

4. **Algorithm Comparison (`/compare` — 60 s)**
   - Highlight the **`Quantum-inspired = classical CPU`** notice and the Sioux Falls **SVG schematic diagram** (explain why it is NOT on Leaflet).
   - Run `sioux_falls`, `30` vehicles, `1.0×` demand, `seed=42`. Show `FW-SO LB`, Cost Index, QUBO problem size (`120` vars), convergence chart, and runtime chart. Point out honestly where `QIGA` or `CGA` wins.

5. **Benchmark Arena (`/benchmark` — 45 s)**
   - Run `repeats=3`, `seed=42`, inspect the ±95% Student-t CI leaderboard and run log.
   - Re-run with the exact same seed to confirm identical numbers. Click **JSON** or **CSV** export.

6. **Analytics (`/analytics` — 30 s)**
   - Refresh to show the newly stored SQLite route requests and benchmark runs, routing provider breakdown, and the documented formulas panel.
