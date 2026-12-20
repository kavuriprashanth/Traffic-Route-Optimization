# Meridian Algorithms, BPR Model & Worked Examples

Every solver runs classically on a CPU (`execution_mode = "classical_cpu"`) in `backend/solvers/`. Nothing in this repository uses quantum hardware.

## Shared Worked Example Network (4-Node Diamond)

To trace each algorithm by hand, use this 4-node directed graph (matching `backend/tests/test_solvers.py`):

| Link | `t0` (min) | Capacity `C` | BPR `b` | BPR `power` |
| :--- | ---: | ---: | ---: | ---: |
| `1 → 2` | 5.0 | 10.0 | 0.15 | 4.0 |
| `2 → 4` | 5.0 | 10.0 | 0.15 | 4.0 |
| `1 → 3` | 6.0 | 20.0 | 0.25 | 3.0 |
| `3 → 4` | 6.0 | 20.0 | 0.25 | 3.0 |
| `2 → 3` | 2.0 | 12.0 | 0.15 | 4.0 |

Simple directed paths from `1` to `4`:
- **P0:** `1 → 2 → 4` (free-flow = `5 + 5 = 10.0 min`)
- **P1:** `1 → 3 → 4` (free-flow = `6 + 6 = 12.0 min`)
- **P2:** `1 → 2 → 3 → 4` (free-flow = `5 + 2 + 6 = 13.0 min`)

---

## 1. BPR Latency Formula (`backend/graph/bpr.py`)

Each link uses its **own** parameters `b` (alpha) and `power` (beta) parsed directly from TNTP (or documented defaults for OSM):

$$
C_{\text{eff}} = C \cdot w_{\text{weather}} \cdot m_{\text{incident}}, \qquad
t(v) = t_0 \left(1 + b \left(\frac{v}{C_{\text{eff}}}\right)^{\text{power}}\right)
$$

**Worked calculation on link `1 → 3`** (`t0 = 6.0, C = 20.0, b = 0.25, power = 3.0`):
- Volume `v = 20`, clear weather (`1.0`), no incident (`1.0`):
  `t(20) = 6 * (1 + 0.25 * (20/20)^3) = 6 * 1.25 = 7.50 min`
- Same volume `v = 20`, lane closure setting capacity to `50%` (`m = 0.5 → C_eff = 10`):
  `t(20) = 6 * (1 + 0.25 * (20/10)^3) = 6 * (1 + 0.25 * 8) = 18.00 min`

**Status bands (`classify_vc`):** Free `< 0.5`, Moderate `0.5–0.8`, Heavy `0.8–1.0`, Severe `≥ 1.0`.

---

## 2. Dijkstra's Shortest Path (`backend/solvers/shortest_path.py`)

Expands the unsettled node with minimum exact distance `g(u)` from the origin using a min-heap. Rejects negative edge weights; handles zero-weight edges and unreachable targets explicitly.

**Trace from `1` to `4` (free-flow):**
1. Pop `1` (`g=0`) → relax `2` (`5`), `3` (`6`).
2. Pop `2` (`g=5`) → relax `4` (`10`), `3` (`5+2=7`, worse than `6` so ignore).
3. Pop `3` (`g=6`) → relax `4` (`6+6=12`, worse than `10`).
4. Pop `4` (`g=10`) → **done**, returns `1 → 2 → 4` (`cost = 10.0`).

---

## 3. A* Search (`backend/solvers/shortest_path.py`)

Uses priority `f(n) = g(n) + h(n)` where `h(n)` never overestimates remaining cost (**admissible**):
- On **WGS84 networks** (Hyderabad): `h(n) = haversine_km(n, dest) / v_max_km_per_min` where `v_max` is `1.001 × max(length_km / free_flow_time_min)` across the graph so straight-line travel time is guaranteed `≤` actual shortest-path time even with coordinate rounding.
- On **schematic networks** (Sioux Falls TNTP): `h(n) = 0.0` (`zero_schematic`), because TNTP node coordinates are not guaranteed true metric travel-time bounds.

On the 5,493-node Hyderabad hub benchmark, A* returned the **exact same cost** as Dijkstra while expanding **16,248 vs 26,600 nodes** (`38.9%` fewer).

---

## 4. Yen's k-Shortest Loop-Free Paths (`backend/solvers/shortest_path.py`)

Finds up to `k` distinct simple paths ordered by ascending cost. For each spur node along the previous shortest path, it blocks outgoing edges shared with already-found paths that have the same root prefix, blocks root nodes to avoid loops, and runs Dijkstra from the spur node to the destination.

**Trace on diamond (`k=3`):**
1. First path `P0 = [1, 2, 4]` (`10.0`).
2. Spur at `1` (block `1→2`) gives `[1, 3, 4]` (`12.0`). Spur at `2` (block `2→4`) gives `[1, 2, 3, 4]` (`13.0`).
3. Pop minimum candidate → `P1 = [1, 3, 4]` (`12.0`).
4. Pop next candidate → `P2 = [1, 2, 3, 4]` (`13.0`).

---

## 5. Frank-Wolfe Traffic Assignment & Reference Lower Bound (`backend/solvers/frank_wolfe.py`)

Solves continuous multi-path flow assignment with **golden-section line search** on `α ∈ [0, 1]`:

- **User Equilibrium (UE — Wardrop 1st principle):** minimizes Beckmann integral `∑ ∫₀^{v_e} t_e(w) dw` using link cost `t_e(v_e)`.
- **System Optimum (SO — Wardrop 2nd principle):** minimizes Total System Travel Time `TSTT(v) = ∑ v_e · t_e(v_e)` using **marginal social cost**:

$$
mc_e(v_e) = \frac{d}{dv_e}[v_e t_e(v_e)] = t_{0,e}\left(1 + b_e (p_e + 1)\left(\frac{v_e}{C_e}\right)^{p_e}\right)
$$

### How the Certified Lower Bound Is Computed
Because BPR `v · t(v)` is convex for `v ≥ 0, b ≥ 0, p ≥ 0`, its linear tangent hyperplane at any feasible iterate `v^k` lies strictly below the true curve everywhere. Therefore, if `y^k` is the all-or-nothing flow minimizing `∑ mc_e(v^k) y_e`:

$$
\text{LB}^k = \text{TSTT}(v^k) + \sum_e mc_e(v^k)(y_e^k - v_e^k) \le \text{TSTT}^*
$$

Taking `LB_best = max_k LB^k` certifies a valid lower bound on **every** feasible routing assignment (continuous or discrete integer vehicles).

**Small numerical illustration (diamond, 20 units `1 → 4`):**
- Free-flow Dijkstra puts all `20` on `1→2→4` (`v/C = 2.0`), giving `t = 5·(1+0.15·16) = 17.0` per link → route `34.0 min` → **`TSTT = 20 × 34.0 = 680.0`**.
- Splitting `10` on `P0` (`v/C = 1.0`, `t = 5.75` each → `11.5`) and `10` on `P1` (`v/C = 0.5`, `t = 6.1875` each → `12.375`) gives **`TSTT = 115.0 + 123.75 = 238.75`** (nearly **3× faster** than greedy shortest path!).

Every solver reports:
`gap_to_bound_pct = ((TSTT_solver - LB_best) / LB_best) * 100`.

---

## 6. Classical Genetic Algorithm (`CGA`, `backend/solvers/metaheuristics.py`)

- **Representation:** Discrete integer chromosome `c[i] ∈ {0..k_i−1}` picking one Yen candidate per trip.
- **Seeding & elitism:** Individual `0` is seeded with `[0, 0, ...]` (free-flow Dijkstra). Top `2` individuals survive unchanged each generation.
- **Operators:** Tournament selection (size 3), uniform crossover, per-gene random mutation (`p = 0.08`).
- **Scoring:** `objective = TSTT + overload_penalty` (quadratic penalty when `V/C > 1.0`).

---

## 7. Quantum-Inspired Genetic Algorithm (`QIGA`, classical CPU)

**How QIGA differs from Classical GA:**
- Instead of storing integer chromosomes and applying crossover/mutation, QIGA stores **q-bit angle registers** `θ[ind][trip][cand]` representing amplitudes `(cos θ, sin θ)`.
- Each generation **observes** a discrete candidate route by sampling from normalized probabilities `p_j = sin²(θ_j)`.
- After evaluating fitness and updating the global best elite, a **rotation-gate update** shifts `θ` toward the best assignment (`θ_best += Δθ`, `θ_obs -= Δθ`, clamped to avoid probability collapse).
- Seeded identically with shortest-path elite reference and initial bias `p_0 = 0.60`.

---

## 8. QUBO Simulated Annealing (`QUBO`, classical CPU)

Each candidate choice `(trip i, path j)` is a binary variable `x_{i,j} ∈ {0, 1}`. Total QUBO variables `N = ∑ k_i`.

$$
E(x) = \sum_{i,j} d_i t_0(\text{path}_{i,j}) x_{i,j}
+ P_{\text{oh}} \sum_i \left(\sum_j x_{i,j} - 1\right)^2
+ P_{\text{cap}} \sum_e \frac{b_e t_{0,e}}{C_e} \left(\sum_{(i,j)\text{ on }e} d_i x_{i,j}\right)^2
$$

- **Why `b·t0/C` (not `t0/C²`):** Both linear (`d·t0`) and quadratic (`b·t0·d_i·d_j/C`) terms share identical units **`veh · min`**, matching exact BPR delay `t0·b·v` at `V/C = 1`.
- **Worked example (2 vehicles, `d=5`, `k=2` on diamond):**
  - `N = 4` variables (`x_{0,0}, x_{0,1}, x_{1,0}, x_{1,1}`).
  - One-hot penalty enforces `x_{0,0} + x_{0,1} = 1` and `x_{1,0} + x_{1,1} = 1`.
  - If both pick `P0` (`x_{0,0} = x_{1,0} = 1`), shared links `1→2` and `2→4` each add quadratic coupling `2 · (0.15·5/10) · 25 = 3.75 veh·min` (penalizing stacking onto one corridor).
- **Solver:** Self-written Metropolis simulated annealer with `O(deg)` incremental `ΔE`, alternating feasible one-hot pair swaps and single-bit flips, cooling geometrically across multiple reads starting from the shortest-path seed. Raw one-hot violations are tracked and repaired if any remain; final routes are always scored with exact nonlinear BPR.
