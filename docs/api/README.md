# Meridian REST API Reference (`/api/v1`)

Interactive OpenAPI docs are served automatically by FastAPI at `/docs` (Swagger UI) and `/redoc`.

## Endpoints

| Method | Path | Purpose |
| :--- | :--- | :--- |
| `GET` | `/api/v1/health` (and `/health`) | Service status, traffic/execution mode flags, network counts, provider booleans (never exposes secrets) |
| `GET` | `/api/v1/networks` | Lists `sioux_falls` (`schematic`) and `hyderabad` (`wgs84`) summaries |
| `GET` | `/api/v1/networks/{network_id}` | Nodes, hubs, and (for schematic Sioux Falls) directed links |
| `GET` | `/api/v1/geocode?q=...&limit=6` | Local 16 Hyderabad hubs first, then cached Nominatim proxy (1 req/s, custom `User-Agent`) |
| `POST` | `/api/v1/route` | Primary route + optional alternatives with segment-level simulated BPR overlay |
| `POST` | `/api/v1/alternatives` | 2–3 distinct alternative routes with pairwise overlap % vs primary |
| `GET` | `/api/v1/simulate` | Current simulated BPR state (24 h curve, condition split, worst corridors, optional segments) |
| `POST` | `/api/v1/simulate` | Update `hour`, `weather_factor`/`weather_preset`, `demand_multiplier` |
| `GET` | `/api/v1/incidents` | List active incidents (optional `?network_id=`) |
| `POST` | `/api/v1/incidents` | Add capacity-reducing incident (`link_id` validated against network graph) |
| `DELETE` | `/api/v1/incidents/{incident_id}` | Clear one incident |
| `DELETE` | `/api/v1/incidents` | Clear all active incidents |
| `POST` | `/api/v1/compare` | Single-scenario run of selected solvers vs Frank-Wolfe SO lower bound |
| `POST` | `/api/v1/benchmark` | Reproducible multi-repeat benchmark (`repeats=1..10`) with 95% Student-t CIs |
| `GET` | `/api/v1/runs` | List stored SQLite benchmark runs and recent route requests |
| `GET` | `/api/v1/runs/{run_id}` | Full stored benchmark run JSON payload |
| `GET` | `/api/v1/analytics/summary` | Aggregate stats from SQLite + documented formulas |

## Routing Provider Priority Chain

1. `valhalla_self_hosted` (`VALHALLA_URL`) — supports `auto`, `motorcycle`, `truck` costing and polyline6 geometry.
2. `stadia_valhalla` (`STADIA_API_KEY`, server-side only) — Valhalla API fallback.
3. `osrm_public` (`OSRM_URL`) — public `driving` fallback (adds an honest `costing_note` for `motorcycle`/`truck`).
4. `hyderabad_osmnx_graph` — offline fallback routing directly on the prebuilt 5,493-node Hyderabad arterial graph with penalized corridor alternatives.

## Quick `curl` Examples

```bash
# Health check
curl http://127.0.0.1:8000/api/v1/health

# Geocode (local hub)
curl "http://127.0.0.1:8000/api/v1/geocode?q=Gachibowli"

# Route alternatives using offline local Hyderabad graph
curl -X POST http://127.0.0.1:8000/api/v1/alternatives \
  -H "Content-Type: application/json" \
  -d '{"origin":{"lat":17.4401,"lng":78.3489},"destination":{"lat":17.4399,"lng":78.4983},"mode":"car","prefer_local_graph":true}'

# Reproducible benchmark
curl -X POST http://127.0.0.1:8000/api/v1/benchmark \
  -H "Content-Type: application/json" \
  -d '{"network_id":"sioux_falls","fleet_size":30,"demand_scale":1.0,"seed":42,"repeats":3}'
```
