# Meridian Graph Data Layer

All routing, simulation, and algorithm modules share two disk-loaded graphs via `backend/graph/loader.py`:

## 1. `sioux_falls` (`backend/data/tntp/`)
- **Source:** Official `bstabler/TransportationNetworks` Sioux Falls TNTP dataset.
- **Coordinate system:** `schematic` (UI must render as a diagram, **never** on a Leaflet street map).
- **Contents:** 24 nodes, 76 directed links, 24 zones, per-link BPR `b` and `power`, OD trip matrix (`<TOTAL OD FLOW> 360600.0`).
- See [tntp/README.md](./tntp/README.md).

## 2. `hyderabad` (`backend/data/hyderabad_graph.json.gz`)
- **Source:** OpenStreetMap road data extracted **offline** via OSMnx (`© OpenStreetMap contributors`, ODbL).
- **Coordinate system:** `wgs84` (EPSG:4326 lat/lon, safe to render on OpenStreetMap tiles).
- **Bounding box:** `[17.30, 78.30, 17.55, 78.55]` (`south, west, north, east`), covering the 16 Hyderabad corridor hubs.
- **Highway classes:** `motorway`, `trunk`, `primary`, `secondary`, `tertiary`, and their `*_link` connectors.
- **Geometry:** OSMnx intersection simplification preserves real road curves as simplified `[[lat, lng], ...]` polylines (`tolerance = 0.00005` deg ≈ 5.5 m, rounded to 5 decimal places).
- **Capacities (simulated heuristic):** OSM rarely provides measured lane saturation flows. Hourly capacities are estimated from highway class × inferred lane count:
  - `motorway`: 1,800 veh/h/lane (default 3 lanes)
  - `motorway_link`: 1,200 veh/h/lane (default 1 lane)
  - `trunk`: 1,400 veh/h/lane (default 2 lanes)
  - `trunk_link`: 1,000 veh/h/lane (default 1 lane)
  - `primary`: 1,100 veh/h/lane (default 2 lanes)
  - `primary_link`: 850 veh/h/lane (default 1 lane)
  - `secondary`: 850 veh/h/lane (default 2 lanes)
  - `secondary_link`: 650 veh/h/lane (default 1 lane)
  - `tertiary`: 650 veh/h/lane (default 1 lane)
  - `tertiary_link`: 500 veh/h/lane (default 1 lane)
- **Regenerating offline:**
  ```bash
  pip install -r backend/requirements-offline.txt
  cd backend && python -m graph.build_hyderabad_graph
  ```
