# API Specification

The Python FastAPI backend exposes endpoints for route optimization, traffic state retrieval, incident simulation, ML travel-time estimation, and benchmark evaluations.

## Base URL
Default: `http://localhost:8000`

## Key Endpoints

- `GET /`: Service metadata and available endpoints.
- `GET /health`: System health and Sioux Falls benchmark network status.
- `GET /traffic/network`: Retrieve current network topology, active incidents, and simulated link flow metrics.
- `POST /routes/optimize`: Compute routes using `QGA`, `QUBO`, `CGA`, `DIJKSTRA`, `ASTAR`, or `ALL` with multi-objective weights.
- `POST /incidents/toggle`: Inject or clear a capacity bottleneck incident on a network link.
- `POST /ml/predict`: Estimate travel time, speed, and congestion ratio from road and temporal features.
- `POST /benchmark/run`: Execute comparative multi-vehicle benchmark across Dijkstra, CGA, QUBO, and QGA.
