# Routing & Optimization Algorithms

## Implemented Classical & Quantum-Inspired Algorithms

### 1. Classical Dijkstra (`dijkstra.py`)
Exact single-source shortest path minimizing non-negative edge costs ($t_0$, `effective_t0`, or distance). Rejects negative weights and returns explicit status codes on empty or disconnected graphs.

### 2. A\* Heuristic Search (`astar.py`)
Informed best-first search $f(n) = g(n) + h(n)$ with unit-consistent admissible heuristics (matches Dijkstra optimal cost on non-negative weights).

### 3. Quantum-Inspired Genetic Algorithm (`qiga/`, `qga.py`)
Classical evolutionary search using Q-bit angle superposition ($\theta \in (0, \pi/2)$), rotation gate updates, and seeded quantum NOT mutation (`rng` parameter). Optimizes a **weighted linear scalarization** across travel time, congestion ($V/C$), distance, estimated fuel, and $\text{CO}_2$ (weighted multi-objective optimization; not non-dominated Pareto sorting).

### 4. Simulated Quantum Annealing (`qubo_annealing.py`)
Classical Metropolis/transverse-field cooling schedule over binary route-choice states, paired with explicit $N \times N$ QUBO matrix construction/validation and flow-rate capacity penalties ($\text{vehicles} / \Delta t$ vs. link capacity).
