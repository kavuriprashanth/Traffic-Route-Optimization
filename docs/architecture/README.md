# System Architecture

## Overview
The platform separates interactive external road routing from an in-memory graph optimization research backend:

1. **Frontend Client & GIS Interface (`src/`, React 19 + TypeScript + Leaflet 1.9)**
   - Geocoding autocomplete (`India hubs -> Photon -> Nominatim`), external road-geometry routing (`Stadia Maps Valhalla -> OSRM fallback`), simulated BPR congestion overlays, structured backend error taxonomy (`ApiService`), and benchmark analytics.
2. **Computational Optimization & Simulation Engine (`python_engine/`)**
   - Implements Dijkstra, A*, Classical GA, QUBO Transverse-Field Annealing (`qubo_annealing.py`), and weighted multi-objective QIGA (`qiga/`) over in-memory Sioux Falls (`24` nodes, `68` links) and OSM graphs.
3. **REST API Layer (`python_engine/api/main.py`)**
   - FastAPI service with snapshot isolation (`_snapshot_network()`), Pydantic validation, and structured HTTP `400`/`404`/`422`/`500` error handling.
4. **Spatial Storage Schema (Planned — `database/schema/001_init.sql`)**
   - PostgreSQL + PostGIS DDL (`SRID 4326`, GiST indexes) is authored for planned persistence; runtime optimization currently executes in-memory without an active database connection.
