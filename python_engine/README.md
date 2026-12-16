# Python Computational & Research Engine

The `python_engine` serves as the backend optimization, simulation, and travel-time estimation engine for the Traffic Route Optimization platform (running in-memory on the 24-node, 68-link Sioux Falls network and custom Graph objects).

## Architecture

- `graph/`: Road network graph representations (`RoadGraph`), Overpass/GeoJSON ingestion (`build_graph.py`), and node mappings.
- `algorithms/`: Classical shortest path (`dijkstra.py`, `astar.py`) and weighted multi-objective Quantum-Inspired Genetic Algorithm (`qiga/`).
- `traffic/`: Bureau of Public Roads (BPR) latency (`bpr.py`), congestion tiers (`congestion.py`), and diurnal/weather flow simulator (`simulator.py`).
- `ml/`: Feature extraction (`features.py`), deterministic peak/weather travel-time estimator (`predict.py`), and training placeholder (`train.py`).
- `api/`: Thread-safe FastAPI REST API (`main.py`) using snapshot isolation (`_snapshot_network()`) so concurrent requests do not serialize.
- `qubo_annealing.py`, `qga.py`, `classical_ga.py`, `traffic_network.py`: Fleet assignment solvers with explicit interval flow-rate conversion and QUBO matrix validation.
- `tests/`: Automated unit and FastAPI integration tests (`pytest tests -v`).

## Running Locally

```bash
pip install -r requirements.txt
uvicorn api.main:app --host 0.0.0.0 --port 8000
```
