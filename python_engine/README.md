# Python Computational & Research Engine

The `python_engine` serves as the backend optimization, simulation, and travel-time estimation engine for the Traffic Route Optimization platform (running in-memory on the 24-node, 68-link Sioux Falls network and custom Graph objects).

## Architecture

- `graph/`: Road network graph representations (`RoadGraph`), Overpass/GeoJSON ingestion (`build_graph.py`), and node mappings.
- `algorithms/`: Classical shortest path (`dijkstra.py`, `astar.py`) and weighted multi-objective Quantum-Inspired Genetic Algorithm (`qiga/`).
- `traffic/`: Bureau of Public Roads (BPR) latency (`bpr.py`), congestion tiers (`congestion.py`), and diurnal/weather flow simulator (`simulator.py`).
- `ml/`: Feature extraction (`features.py`), deterministic peak/weather travel-time estimator (`predict.py`), and training placeholder (`train.py`).
- `api/`: Thread-safe FastAPI REST API (`main.py`) using snapshot isolation (`_snapshot_network()`) so concurrent requests do not serialize.
- `qga.py`: Fleet route-candidate assignment using Q-bit angle sampling and a TSTT-plus-bottleneck fitness objective.
- `qubo_annealing.py`, `classical_ga.py`, `traffic_network.py`: Fleet assignment solvers and the shared Sioux Falls network/traffic evaluation model. QUBO matrix validation and interval flow-rate conversion are implemented in their respective QUBO and network modules.
- `tests/`: Automated unit and FastAPI integration tests (`pytest tests -v`).

## Fleet QGA (`qga.py`)

`run_qga(network, vehicle_trips, pop_size=20, max_generations=25, delta_theta_base=0.04 * math.pi, seed=None)` independently optimizes a candidate route for each trip. It asks the network for up to four candidate paths per trip, samples each route using its Q-bit angle probability (`sin(theta) ** 2`), and evaluates the resulting fleet assignment.

Fitness is `metrics["tstt"] + 25 * metrics["severe_bottlenecks"]`. Each generation records the best-so-far and average population fitness. The global-best route guides angle rotations; the rotation step decays over generations, with a 5% reflection-and-jitter mutation chance. Supplying `seed` makes the random sampling and mutation reproducible.

On success, the result includes `best_routes`, `best_fitness`, network `metrics`, and per-generation `history`. An empty trip list returns `None`; if any trip has no candidate paths, the result has status `no_path_found` and no metrics or routes. This fleet QGA is separate from the weighted multi-objective solver in `algorithms/qiga/`.

## Running Locally

```bash
pip install -r requirements.txt
uvicorn api.main:app --host 0.0.0.0 --port 8000
```
