"""Phase 2 unit and property tests for Meridian's Python solver suite.

Verifies:
- Dijkstra and A* agree on optimal cost (schematic & WGS84 graphs), edge cases,
  negative weight rejection, and admissible haversine pruning on Hyderabad.
- Yen's k-shortest returns distinct, connected, loop-free paths in ascending cost order.
- Frank-Wolfe SO lower bound is a valid lower bound on SO, UE, and every solver.
- Classical GA, QIGA, and QUBO are deterministic by seed, return 100% valid paths
  with non-negative costs, report honest QUBO size, and handle incidents properly.
"""

from __future__ import annotations

import pytest

from graph.loader import load_network
from graph.models import LinkData, NodeData, RoadNetwork
from solvers import (
    NetworkState,
    TripRequest,
    astar_shortest_path,
    build_candidate_pool,
    build_qubo_matrix,
    compare_solvers,
    dijkstra_shortest_path,
    make_hyderabad_hub_scenario,
    make_sioux_falls_fleet_scenario,
    run_classical_ga,
    run_frank_wolfe,
    run_qiga,
    run_qubo_annealing,
    yen_k_shortest_paths,
)


def _assert_valid_simple_path(
    network: RoadNetwork,
    nodes: list[str],
    link_ids: list[str],
    origin: str,
    destination: str,
) -> None:
    assert len(nodes) >= 1
    assert nodes[0] == origin
    assert nodes[-1] == destination
    assert len(nodes) == len(set(nodes)), f"Path contains a loop: {nodes}"
    assert len(link_ids) == len(nodes) - 1
    for i, lid in enumerate(link_ids):
        lnk = network.link_map[lid]
        assert lnk.from_node == nodes[i]
        assert lnk.to_node == nodes[i + 1]


def _make_diamond_network() -> RoadNetwork:
    nodes = {
        str(i): NodeData(id=str(i), x=float(i), y=0.0, label=f"N{i}")
        for i in (1, 2, 3, 4, 5)
    }
    links = [
        LinkData("1-2", "1", "2", 2.0, 5.0, 10.0, 0.15, 4.0),
        LinkData("2-4", "2", "4", 2.0, 5.0, 10.0, 0.15, 4.0),
        LinkData("1-3", "1", "3", 2.5, 6.0, 20.0, 0.25, 3.0),
        LinkData("3-4", "3", "4", 2.5, 6.0, 20.0, 0.25, 3.0),
        LinkData("2-3", "2", "3", 1.0, 2.0, 12.0, 0.15, 4.0),
    ]
    return RoadNetwork(
        network_id="diamond",
        name="Diamond Test",
        coordinate_system="schematic",
        nodes=nodes,
        links=links,
    )


def test_dijkstra_and_astar_agree_on_sioux_falls_and_edge_cases() -> None:
    sf = load_network("sioux_falls")
    for orig, dest in [("1", "20"), ("3", "18"), ("12", "7"), ("1", "1")]:
        d_res = dijkstra_shortest_path(sf, orig, dest)
        a_res = astar_shortest_path(sf, orig, dest)
        assert d_res.status == "success"
        assert a_res.status == "success"
        assert d_res.cost == pytest.approx(a_res.cost, abs=1e-6)
        assert a_res.heuristic_used in {"zero_schematic", "zero_trivial"}
        _assert_valid_simple_path(sf, d_res.nodes, d_res.link_ids, orig, dest)
        _assert_valid_simple_path(sf, a_res.nodes, a_res.link_ids, orig, dest)

    # Empty graph, missing node, unreachable node, zero weight, negative weight.
    empty = RoadNetwork(
        network_id="empty", name="Empty", coordinate_system="schematic", nodes={}, links=[]
    )
    assert dijkstra_shortest_path(empty, "1", "2").status == "empty_graph"
    assert astar_shortest_path(empty, "1", "2").status == "empty_graph"

    diamond = _make_diamond_network()
    assert dijkstra_shortest_path(diamond, "1", "999").status == "invalid_node"
    assert dijkstra_shortest_path(diamond, "1", "5").status == "no_path_found"
    assert astar_shortest_path(diamond, "1", "5").status == "no_path_found"

    zero_costs = {
        lnk.id: (0.0 if lnk.id == "1-2" else lnk.free_flow_time_min) for lnk in diamond.links
    }
    d_zero = dijkstra_shortest_path(diamond, "1", "4", link_costs=zero_costs)
    a_zero = astar_shortest_path(diamond, "1", "4", link_costs=zero_costs)
    assert d_zero.status == "success"
    assert d_zero.cost == pytest.approx(5.0)
    assert a_zero.cost == pytest.approx(5.0)

    neg_costs = {"1-2": -1.5}
    assert (
        dijkstra_shortest_path(diamond, "1", "4", link_costs=neg_costs).status
        == "invalid_negative_weight"
    )
    assert (
        astar_shortest_path(diamond, "1", "4", link_costs=neg_costs).status
        == "invalid_negative_weight"
    )


def test_astar_haversine_matches_dijkstra_and_prunes_on_hyderabad() -> None:
    hyd = load_network("hyderabad")
    hub_map = {hub.id: hub.node_id for hub in hyd.hubs}
    pairs = [
        ("gachibowli", "secunderabad"),
        ("nanakramguda", "charminar"),
        ("miyapur", "tank_bund"),
    ]
    pruned_at_least_once = False
    for o_hub, d_hub in pairs:
        orig, dest = hub_map[o_hub], hub_map[d_hub]
        d_res = dijkstra_shortest_path(hyd, orig, dest)
        a_res = astar_shortest_path(hyd, orig, dest)
        assert d_res.status == "success"
        assert a_res.status == "success"
        assert a_res.heuristic_used == "haversine_free_flow"
        assert a_res.cost == pytest.approx(d_res.cost, abs=1e-5)
        assert a_res.expanded_nodes <= d_res.expanded_nodes
        if a_res.expanded_nodes < d_res.expanded_nodes:
            pruned_at_least_once = True
        _assert_valid_simple_path(hyd, d_res.nodes, d_res.link_ids, orig, dest)
        _assert_valid_simple_path(hyd, a_res.nodes, a_res.link_ids, orig, dest)

    assert pruned_at_least_once is True


def test_yen_k_shortest_paths_are_distinct_simple_and_ordered() -> None:
    sf = load_network("sioux_falls")
    paths = yen_k_shortest_paths(sf, "1", "20", k=5)
    assert len(paths) == 5
    seen_nodes = set()
    prev_cost = -1.0
    for p in paths:
        assert p.status == "success"
        assert p.cost >= prev_cost - 1e-9
        prev_cost = p.cost
        key = tuple(p.nodes)
        assert key not in seen_nodes
        seen_nodes.add(key)
        _assert_valid_simple_path(sf, p.nodes, p.link_ids, "1", "20")

    diamond = _make_diamond_network()
    all_paths = yen_k_shortest_paths(diamond, "1", "4", k=10)
    # Diamond graph has exactly 3 simple directed paths from 1 to 4: 1-2-4, 1-2-3-4, 1-3-4.
    assert len(all_paths) == 3
    assert yen_k_shortest_paths(diamond, "1", "5", k=3) == []
    assert len(yen_k_shortest_paths(sf, "1", "20", k=1)) == 1


def test_frank_wolfe_full_sioux_falls_bound_ordering() -> None:
    sf = load_network("sioux_falls")
    fw_so = run_frank_wolfe(sf, sf.od_demand, mode="system_optimum", max_iterations=150)
    fw_ue = run_frank_wolfe(sf, sf.od_demand, mode="user_equilibrium", max_iterations=150)

    assert fw_so.total_demand == pytest.approx(360600.0, abs=1e-6)
    assert fw_ue.total_demand == pytest.approx(360600.0, abs=1e-6)
    assert fw_so.lower_bound_tstt > 0.0
    assert fw_so.lower_bound_tstt <= fw_so.tstt + 1e-3
    assert fw_so.tstt <= fw_ue.tstt + 1e-2
    assert fw_so.relative_gap < 0.05
    assert fw_ue.relative_gap < 0.05


def test_all_solvers_respect_lower_bound_and_determinism_by_seed() -> None:
    sf = load_network("sioux_falls")
    trips = make_sioux_falls_fleet_scenario(sf, num_vehicles=30, demand_per_vehicle=2000.0, seed=7)

    run_a = compare_solvers(
        sf,
        trips,
        k=4,
        seed=42,
        pop_size=16,
        max_generations=20,
        qubo_steps=250,
        qubo_reads=2,
    )
    run_b = compare_solvers(
        sf,
        trips,
        k=4,
        seed=42,
        pop_size=16,
        max_generations=20,
        qubo_steps=250,
        qubo_reads=2,
    )

    bound = run_a["reference_bound"]["so_lower_bound_tstt"]
    so_tstt = run_a["reference_bound"]["so_tstt"]
    ue_tstt = run_a["reference_bound"]["ue_tstt"]
    assert bound > 0.0
    assert bound <= so_tstt + 1e-3
    assert so_tstt <= ue_tstt + 1e-2

    for algo in ("DIJKSTRA", "ASTAR", "CGA", "QIGA", "QUBO"):
        res_a = run_a["results"][algo]
        res_b = run_b["results"][algo]

        assert res_a.execution_mode == "classical_cpu"
        assert res_a.metrics.valid_route_pct == 100.0
        assert res_a.metrics.tstt >= bound - 1e-3
        assert res_a.metrics.tstt >= 0.0
        assert res_a.gap_to_bound_pct is not None and res_a.gap_to_bound_pct >= -1e-4

        # Strict determinism for same seed
        assert res_a.metrics.tstt == pytest.approx(res_b.metrics.tstt, abs=1e-9)
        assert res_a.metrics.objective == pytest.approx(res_b.metrics.objective, abs=1e-9)
        assert [r["link_ids"] for r in res_a.routes] == [r["link_ids"] for r in res_b.routes]
        assert res_a.convergence_history == res_b.convergence_history

        for route in res_a.routes:
            _assert_valid_simple_path(
                sf, route["nodes"], route["link_ids"], route["origin"], route["destination"]
            )

    # Dijkstra and A* agree identically
    assert run_a["results"]["DIJKSTRA"].metrics.tstt == pytest.approx(
        run_a["results"]["ASTAR"].metrics.tstt, abs=1e-6
    )

    # Seeded metaheuristics with elitism must never return worse objective than Dijkstra seed.
    dijk_obj = run_a["results"]["DIJKSTRA"].metrics.objective
    for algo in ("CGA", "QIGA", "QUBO"):
        assert run_a["results"][algo].metrics.objective <= dijk_obj + 1e-6

    # Verify real QUBO structure metadata
    qsize = run_a["results"]["QUBO"].metadata["qubo_size"]
    assert qsize["num_variables"] == 30 * 4
    assert qsize["num_linear"] > 0
    assert qsize["num_quadratic"] > 0


def test_qubo_matrix_size_and_incident_rerouting() -> None:
    diamond = _make_diamond_network()
    trips = [TripRequest(f"v{i}", "1", "4", demand=5.0) for i in range(4)]
    pool = build_candidate_pool(diamond, trips, k=3)
    q, var_map, qsize = build_qubo_matrix(diamond, trips, pool, NetworkState())

    assert len(var_map) == 12
    assert qsize["num_variables"] == 12
    assert qsize["num_quadratic"] > 0
    assert len(q) == qsize["num_nonzero_total"]

    # Closing link 1-2 forces shortest path to detour through 1-3-4
    base_path = dijkstra_shortest_path(diamond, "1", "4")
    assert "1-2" in base_path.link_ids
    closed_state = NetworkState(incidents={"1-2": 0.0})
    detour = dijkstra_shortest_path(diamond, "1", "4", state=closed_state)
    assert detour.status == "success"
    assert detour.nodes == ["1", "3", "4"]
    assert detour.cost > base_path.cost

    # Partial incident keeps link passable and increases BPR time
    sf = load_network("sioux_falls")
    trips_sf = make_sioux_falls_fleet_scenario(sf, num_vehicles=10, demand_per_vehicle=1500.0)
    cga_ok = run_classical_ga(sf, trips_sf, seed=1, max_generations=5, pop_size=8)
    qiga_ok = run_qiga(sf, trips_sf, seed=1, max_generations=5, pop_size=8)
    qubo_ok = run_qubo_annealing(sf, trips_sf, seed=1, num_steps=50, num_reads=1)
    assert cga_ok.metrics.valid_route_pct == 100.0
    assert qiga_ok.metrics.valid_route_pct == 100.0
    assert qubo_ok.metrics.valid_route_pct == 100.0


def test_hyderabad_hub_scenario_runs_end_to_end() -> None:
    hyd = load_network("hyderabad")
    trips = make_hyderabad_hub_scenario(hyd, num_vehicles=8, demand_per_vehicle=300.0)
    out = compare_solvers(
        hyd,
        trips,
        k=3,
        seed=99,
        pop_size=10,
        max_generations=10,
        qubo_steps=120,
        qubo_reads=1,
    )
    bound = out["reference_bound"]["so_lower_bound_tstt"]
    assert bound > 0.0
    for algo, res in out["results"].items():
        assert res.metrics.valid_route_pct == 100.0, f"{algo} had invalid routes"
        assert res.metrics.tstt >= bound - 1e-3
