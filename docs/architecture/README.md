# Meridian System Architecture

Meridian combines two modes — **Navigate** and **Lab** — on **one shared directed road graph** loaded cleanly from disk by the Python backend.

## Architecture Diagram

```mermaid
flowchart LR
  subgraph Client["Frontend (React 19 + JS/JSX + Vite + Tailwind v4)"]
    UI["6 Pages: Overview, Route Planner,\nTraffic Intelligence, Algorithm Comparison,\nBenchmark Arena, Analytics"]
    OSM["OpenStreetMap Raster Tiles\n(© OpenStreetMap contributors)"]
    UI --> OSM
  end

  subgraph API["Backend (FastAPI + Pydantic v2, Python 3.12+)"]
    GW["REST API /api/v1/*\n(no secrets sent to browser)"]
    TRAF["TrafficStateManager\n(simulated BPR, diurnal curve, incidents)"]
    ROUTE["RoutingProxy\n(polyline6 decoder + BPR overlay)"]
    GEO["GeocodingProxy\n(local hubs + 1 req/s cached Nominatim)"]
    LAB["Solver Suite (classical CPU)\nDijkstra, A*, Yen k-shortest,\nFrank-Wolfe UE/SO, CGA, QIGA, QUBO SA"]
    STORE[("SQLite RunStore\n(benchmark_runs & route_requests)")]
  end

  subgraph Graphs["Disk-Only Shared Graph Data"]
    HYD["hyderabad_graph.json.gz\n(5,493 nodes / 10,712 edges, WGS84,\nprebuilt offline via OSMnx)"]
    SF["Sioux Falls TNTP\n(24 nodes / 76 links, schematic,\nOD demand = 360,600)"]
  end

  subgraph Ext["External / Optional Services (Backend Only)"]
    VAL["Valhalla (self-hosted profile,\n~1 GB RAM)"]
    STA["Stadia Maps Valhalla\n(server-side STADIA_API_KEY)"]
    OSRM["OSRM Public Fallback"]
    NOM["Nominatim Geocoder\n(1 req/s + User-Agent)"]
  end

  UI -->|"HTTP JSON /api/v1"| GW
  GW --> TRAF
  GW --> ROUTE
  GW --> GEO
  GW --> LAB
  GW --> STORE
  TRAF --> HYD
  TRAF --> SF
  LAB --> HYD
  LAB --> SF
  ROUTE -->|"1st"| VAL
  ROUTE -->|"2nd"| STA
  ROUTE -->|"3rd"| OSRM
  ROUTE -->|"4th (offline)"| HYD
  GEO --> NOM
```

## Key Design Decisions

1. **One Python solver implementation:** All duplicate JS/TS solvers from the original repo were removed. Every route optimization, traffic assignment, and benchmark runs in `backend/solvers/`.
2. **One shared road graph:** Route Planner overlays segment-level simulated BPR congestion from `TrafficStateManager` onto whichever routing engine supplied the geometry (Valhalla, Stadia, OSRM, or the local Hyderabad OSMnx graph). Active incidents affect both Navigate and Lab immediately.
3. **Schematic vs Geographic separation:** Sioux Falls TNTP carries `coordinate_system = "schematic"` and returns `lat: null, lng: null` so it is rendered exclusively as an SVG diagram, never on a Leaflet street map. Hyderabad carries `coordinate_system = "wgs84"`.
4. **Server-side keys only:** `VITE_STADIA_API_KEY` was removed from the frontend bundle. `STADIA_API_KEY`, `VALHALLA_URL`, `OSRM_URL`, and `NOMINATIM_USER_AGENT` exist solely in the backend environment.
5. **Offline graph preparation:** OSMnx is only in `backend/requirements-offline.txt` to regenerate `backend/data/hyderabad_graph.json.gz` (0.57 MB gzipped). API runtime depends only on NetworkX and standard library `gzip`/`json`.
6. **Lightweight persistence:** `sqlite3` (`backend/app/storage.py`) stores run history and route requests with zero extra containers. PostgreSQL + PostGIS can be added later if multi-user spatial querying is needed.
