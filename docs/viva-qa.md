# Viva Guide: How to Explain Meridian (Q&A)

## 1. What is Meridian in one sentence?
Meridian is a route decision-support platform with a built-in, reproducible algorithm lab. Both **Navigate** (real road routing) and **Lab** (fleet optimization benchmarks) run on **one shared directed road graph** and evaluate congestion with the **BPR formula**.

## 2. What was broken in the original project that you rebuilt?
1. The "Sioux Falls" graph was hardcoded incorrectly (68 links, capacities 35–60, no coordinates). Replaced with verbatim TNTP data (24 nodes, 76 links, exact OD total `360,600.0`).
2. Metaheuristics lost badly (2.5×–2.9× worse than Dijkstra) because they initialized uniformly without shortest-path seeding. Fixed with shortest-path seeding, elitism, and a proper Frank-Wolfe lower bound.
3. Solvers existed three times (JS, TS, Python) and the map planner never talked to Python. Consolidated to one Python backend (`backend/solvers/`).
4. Congestion came from synthetic distance bands instead of per-link BPR. Replaced with shared-graph BPR.
5. `VITE_STADIA_API_KEY` leaked into the browser bundle. Moved all API keys strictly to the backend.
6. `build_graph.py` collapsed roads to start-to-end straight lines. Replaced with an offline OSMnx pipeline preserving intersections and curved geometry (`3,948` curved edges in `0.57 MB` gzipped).

## 3. Is the traffic data live?
**No.** Unless a real sensor feed is connected, all congestion is **simulated** with the Bureau of Public Roads (BPR) latency formula driven by a deterministic diurnal curve (morning 09:00 and evening 17:30 peaks), weather multiplier, and user-injected incidents. Every UI screen labels this clearly.

## 4. Are QIGA and QUBO running on a quantum computer?
**No.** Both are **quantum-inspired classical algorithms** executed on a normal CPU (`execution_mode = "classical_cpu"`). We never claim quantum speedup or quantum hardware.

## 5. How is QIGA actually different from Classical GA?
Classical GA keeps explicit integer chromosomes and applies tournament selection, crossover, and mutation. QIGA stores **probability-amplitude angles** `θ` (`cos θ, sin θ`), samples candidate routes from `sin²(θ)`, and updates angles toward the global best using **rotation gates**.

## 6. Why did Classical GA beat QIGA and QUBO under heavy Sioux Falls congestion?
That is an honest experimental result. BPR delay grows **quartically** (`(v/C)^4 · v`). QUBO's quadratic matrix approximates that congestion term at second order (`b·t0/C`), so at very high `V/C` (`2.5–7.4`) the quadratic proxy diverges from exact quartic BPR delay. Meanwhile QIGA edged out CGA on `SF Light` (`+0.09%` vs `+0.12%`) and QUBO edged out both on `Hyderabad Hubs` (`636,099.8` vs `636,150.6` and `636,195.3`).

## 7. How do you know your reference bound is really a lower bound?
`TSTT(v) = ∑ v_e · t_e(v_e)` is convex in link flow `v` for non-negative BPR parameters. At any Frank-Wolfe iterate `v^k`, minimizing the tangent hyperplane over the feasible flow polytope yields `LB^k = TSTT(v^k) + ∑ mc_e(v^k)(y_e^k - v_e^k) ≤ TSTT*`. Because continuous System Optimum allows fractional splitting, `LB_best` is a guaranteed lower bound for every discrete integer routing solver too.

## 8. Why isn't Sioux Falls plotted on the Leaflet map?
TNTP Sioux Falls is a classic academic benchmark tagged `coordinate_system = "schematic"` in our data model (`node.lat` and `node.lng` return `None`). The frontend renders it strictly as an SVG diagram so nobody confuses schematic benchmark coordinates with real street routing.

## 9. How does routing stay working if Valhalla or Stadia isn't available?
`RoutingProxy` tries providers in strict order: self-hosted Valhalla → Stadia Maps Valhalla (backend key) → public OSRM (with an honest costing fallback note for motorcycle/truck) → the local prebuilt 5,493-node Hyderabad OSMnx graph using penalized corridor alternatives.

## 10. How do you respect Nominatim's usage policy?
All geocoding goes through `GET /api/v1/geocode`. It searches the 16 local Hyderabad hubs first, sends a descriptive `User-Agent`, enforces a thread-safe 1 req/s rate limit, and caches normalized queries.

## 11. Why did you remove `ml/train.py`?
In the original repo it was a print-statement stub with no real training dataset or evaluation metrics. Per our honesty rules, we removed fake ML claims instead of dressing up a heuristic as a prediction model.

## 12. How do you prove reproducibility?
Every solver uses an explicit seeded `random.Random(seed)` instance (no `Math.random` or global RNG state). Calling `POST /api/v1/benchmark` twice with the same `seed` yields byte-identical TSTT, convergence history, routes, and CI bounds (verified in `test_solvers.py` and `test_api.py`).
