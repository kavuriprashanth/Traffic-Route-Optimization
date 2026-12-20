"""Single-source-of-truth Python solver suite for Meridian."""

from solvers.frank_wolfe import AssignmentResult, run_frank_wolfe, trips_to_od_demand
from solvers.metaheuristics import (
    build_candidate_pool,
    build_qubo_matrix,
    run_astar_fleet,
    run_classical_ga,
    run_dijkstra_fleet,
    run_qiga,
    run_qubo_annealing,
)
from solvers.runner import (
    compare_solvers,
    make_hyderabad_hub_scenario,
    make_sioux_falls_fleet_scenario,
)
from solvers.shortest_path import (
    astar_shortest_path,
    dijkstra_shortest_path,
    yen_k_shortest_paths,
)
from solvers.types import (
    FleetMetrics,
    NetworkState,
    PathResult,
    SolverResult,
    TripRequest,
    evaluate_assignment,
)

__all__ = [
    "AssignmentResult",
    "FleetMetrics",
    "NetworkState",
    "PathResult",
    "SolverResult",
    "TripRequest",
    "astar_shortest_path",
    "build_candidate_pool",
    "build_qubo_matrix",
    "compare_solvers",
    "dijkstra_shortest_path",
    "evaluate_assignment",
    "make_hyderabad_hub_scenario",
    "make_sioux_falls_fleet_scenario",
    "run_astar_fleet",
    "run_classical_ga",
    "run_dijkstra_fleet",
    "run_frank_wolfe",
    "run_qiga",
    "run_qubo_annealing",
    "trips_to_od_demand",
    "yen_k_shortest_paths",
]
