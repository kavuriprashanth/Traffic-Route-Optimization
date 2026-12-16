# Research & Theoretical Foundations

This directory documents mathematical models used in the simulation and optimization platform.

## Formulations & Scope

### 1. Bureau of Public Roads (BPR) Congestion Latency
$$t_e(V_e) = t_0(e) \cdot \left[ 1 + \alpha \cdot \left( \frac{V_e}{C_{e,\text{eff}}} \right)^\beta \right]$$
where $\alpha = 0.15$, $\beta = 4.0$, $V_e$ is flow rate over assignment interval $\Delta t$, and $C_{e,\text{eff}}$ scales base capacity by weather and active incidents.

### 2. Q-bit Representation (Classical Simulation)
$$|\psi\rangle = \cos(\theta)|0\rangle + \sin(\theta)|1\rangle, \quad |\alpha|^2 + |\beta|^2 = 1$$
Simulated on classical CPUs with seeded rotation gates and weighted scalar fitness; this does not execute on quantum hardware.

### 3. Theoretical Price of Anarchy vs. Implemented Benchmark Comparison
In routing theory, $\text{PoA} = \text{TSTT}(\text{UE}) / \text{TSTT}(\text{SO})$ compares exact Wardrop User Equilibrium against Centralized System Optimum. Because the benchmark modules evaluate static shortest-path Dijkstra against finite-generation heuristics (`CGA`, `QUBO`, `QGA`) rather than iterative equilibrium solvers, application analytics label this metric **Benchmark Total Travel Time Comparison** (`TSTT Ratio`) rather than formal PoA.
