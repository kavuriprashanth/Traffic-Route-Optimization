"""
Comprehensive unit tests for routing, QIGA, QUBO matrix/unit math, Classical GA, and BPR congestion models.
"""
import unittest
from types import SimpleNamespace

from traffic_network import TrafficNetwork
from traffic.bpr import calculate_bpr_latency
from traffic.congestion import classify_congestion_level
from traffic.simulator import TrafficSimulator
from algorithms.dijkstra import dijkstra_shortest_path
from algorithms.astar import astar_shortest_path
from algorithms.qiga import qiga_optimize
from qubo_annealing import (
    run_qubo,
    validate_qubo_matrix,
    evaluate_qubo_binary,
    build_link_qubo_matrix,
)
from classical_ga import run_classical_ga, run_dijkstra


def _make_custom_graph(nodes, links):
    adj = {}
    link_map = {}
    for lnk in links:
        entry = dict(lnk)
        entry.setdefault("distance", round(float(entry.get("t0", 1.0)) * 0.8, 2))
        link_map[entry["id"]] = entry
        adj.setdefault(entry["from"], []).append(entry)

    def get_effective_edge_t0(link):
        return float(link["t0"])

    return SimpleNamespace(
        nodes=list(nodes),
        links=list(link_map.values()),
        _adj=adj,
        _link_map=link_map,
        weather_factor=1.0,
        assignment_interval_hours=1.0,
        incidents={},
        get_effective_edge_t0=get_effective_edge_t0,
        get_effective_capacity=lambda l: float(l.get("capacity", 50.0)),
    )


class TestAlgorithms(unittest.TestCase):
    def setUp(self):
        self.network = TrafficNetwork("Sioux Falls Test Network")

    def _assert_connected_path(self, network, path_nodes, edge_ids, origin, dest):
        self.assertGreaterEqual(len(path_nodes), 1)
        self.assertEqual(path_nodes[0], origin)
        self.assertEqual(path_nodes[-1], dest)
        self.assertEqual(len(edge_ids), max(0, len(path_nodes) - 1))
        for i, lid in enumerate(edge_ids):
            lnk = network._link_map[lid]
            self.assertEqual(lnk["from"], path_nodes[i])
            self.assertEqual(lnk["to"], path_nodes[i + 1])

    def test_dijkstra_and_astar_agree_on_optimal_cost(self):
        for orig, dest in [(1, 20), (3, 18), (12, 7), (1, 1)]:
            d_res = dijkstra_shortest_path(self.network, orig, dest, weight_key="t0")
            a_res = astar_shortest_path(self.network, orig, dest, weight_key="t0")
            self.assertEqual(d_res["status"], "success")
            self.assertEqual(a_res["status"], "success")
            self.assertAlmostEqual(d_res["cost"], a_res["cost"], places=4)
            self._assert_connected_path(self.network, d_res["path"], d_res["edges"], orig, dest)
            self._assert_connected_path(self.network, a_res["path"], a_res["edges"], orig, dest)

    def test_dijkstra_and_astar_handle_zero_weight_and_disconnected_and_empty_graphs(self):
        zero_graph = _make_custom_graph(
            [1, 2, 3, 4],
            [
                {"id": "1-2", "from": 1, "to": 2, "t0": 0.0, "capacity": 50},
                {"id": "2-3", "from": 2, "to": 3, "t0": 3.5, "capacity": 50},
            ],
        )
        d_zero = dijkstra_shortest_path(zero_graph, 1, 3, weight_key="t0")
        a_zero = astar_shortest_path(zero_graph, 1, 3, weight_key="t0")
        self.assertEqual(d_zero["status"], "success")
        self.assertEqual(d_zero["cost"], 3.5)
        self.assertEqual(a_zero["cost"], 3.5)

        d_unreachable = dijkstra_shortest_path(zero_graph, 1, 4, weight_key="t0")
        a_unreachable = astar_shortest_path(zero_graph, 1, 4, weight_key="t0")
        self.assertEqual(d_unreachable["status"], "no_path_found")
        self.assertEqual(a_unreachable["status"], "no_path_found")
        self.assertEqual(d_unreachable["path"], [])

        single_graph = _make_custom_graph([99], [])
        self.assertEqual(dijkstra_shortest_path(single_graph, 99, 99)["path"], [99])
        self.assertEqual(dijkstra_shortest_path(single_graph, 99, 99)["cost"], 0.0)

        empty_graph = _make_custom_graph([], [])
        self.assertEqual(dijkstra_shortest_path(empty_graph, 1, 2)["status"], "empty_graph")
        self.assertEqual(astar_shortest_path(empty_graph, 1, 2)["status"], "empty_graph")

    def test_negative_edge_weight_rejected(self):
        bad_graph = _make_custom_graph(
            [1, 2],
            [{"id": "1-2", "from": 1, "to": 2, "t0": -2.0, "capacity": 50}],
        )
        d_neg = dijkstra_shortest_path(bad_graph, 1, 2, weight_key="t0")
        a_neg = astar_shortest_path(bad_graph, 1, 2, weight_key="t0")
        self.assertEqual(d_neg["status"], "invalid_negative_weight")
        self.assertEqual(a_neg["status"], "invalid_negative_weight")
        self.assertEqual(d_neg["path"], [])
        self.assertEqual(a_neg["path"], [])

    def test_qiga_valid_connected_route_and_strict_seed_determinism_with_mutation(self):
        # Large generation/population budget ensures apply_quantum_mutation fires repeatedly with seeded rng
        res_a = qiga_optimize(self.network, origin=1, destination=20, pop_size=30, max_generations=25, seed=123)
        res_b = qiga_optimize(self.network, origin=1, destination=20, pop_size=30, max_generations=25, seed=123)
        self.assertEqual(res_a["status"], "success")
        self.assertEqual(res_a["fitness"], res_b["fitness"])
        self.assertEqual(res_a["history"], res_b["history"])
        self.assertEqual(res_a["best_route"]["nodes"], res_b["best_route"]["nodes"])
        self._assert_connected_path(
            self.network,
            res_a["best_route"]["nodes"],
            res_a["best_route"]["link_ids"],
            1,
            20,
        )

        # Invalid/nonexistent node and disconnected valid nodes must fail cleanly
        res_bad_node = qiga_optimize(self.network, origin=1, destination=999, pop_size=10, max_generations=5, seed=1)
        self.assertEqual(res_bad_node["status"], "invalid_node")
        self.assertIsNone(res_bad_node["best_route"])

        disc = _make_custom_graph([1, 2, 3], [{"id": "1-2", "from": 1, "to": 2, "t0": 4.0, "capacity": 40}])
        disc.find_candidate_paths = lambda o, d, k=4: []
        res_disc = qiga_optimize(disc, origin=1, destination=3, pop_size=6, max_generations=5, seed=1)
        self.assertEqual(res_disc["status"], "no_path_found")
        self.assertIsNone(res_disc["best_route"])

    def test_qubo_matrix_validation_capacity_violations_and_unit_intervals(self):
        # 1. Invalid QUBO matrices must fail validation and raise ValueError in evaluator
        ok_empty, _ = validate_qubo_matrix([])
        ok_nonsquare, _ = validate_qubo_matrix([[1.0, 2.0]])
        ok_nan, _ = validate_qubo_matrix([[float("nan")]])
        self.assertFalse(ok_empty)
        self.assertFalse(ok_nonsquare)
        self.assertFalse(ok_nan)

        with self.assertRaises(ValueError):
            evaluate_qubo_binary([], [])
        with self.assertRaises(ValueError):
            evaluate_qubo_binary([[1.0, 0.0], [0.0, 1.0]], [2, 0])
        with self.assertRaises(ValueError):
            evaluate_qubo_binary([[1.0, 0.0], [0.0, 1.0]], [1])

        # 2. Valid QUBO matrix construction & energy evaluation over two-vehicle candidates
        trips = [{"id": 0, "origin": 1, "dest": 6}, {"id": 1, "origin": 1, "dest": 6}]
        cands = [self.network.find_candidate_paths(t["origin"], t["dest"], 2) for t in trips]
        q_mat = build_link_qubo_matrix(cands, self.network, interval_hours=1.0)
        is_valid, _ = validate_qubo_matrix(q_mat)
        self.assertTrue(is_valid)

        vec_same = [1, 0, 1, 0]  # Both vehicles on same shared link
        vec_split = [1, 0, 0, 1]  # Split across distinct paths
        e_same = evaluate_qubo_binary(q_mat, vec_same)
        self.assertTrue(isinstance(e_same, float))

        # 3. Flow-rate interval sensitivity & capacity violations
        net_1h = TrafficNetwork("Interval 1h", assignment_interval_hours=1.0)
        net_half_h = TrafficNetwork("Interval 0.5h", assignment_interval_hours=0.5)
        heavy_trips = [{"id": i, "origin": 1, "dest": 6} for i in range(60)]
        q_1h = run_qubo(net_1h, heavy_trips, max_steps=15, seed=42)
        q_half = run_qubo(net_half_h, heavy_trips, max_steps=15, seed=42)
        self.assertEqual(q_1h["status"], "success")
        self.assertEqual(q_half["status"], "success")
        # Halving interval doubles veh/hr arrival rate -> strictly higher congestion V/C & TSTT
        self.assertGreater(q_half["metrics"]["max_vc"], q_1h["metrics"]["max_vc"])
        self.assertGreater(q_half["metrics"]["tstt"], q_1h["metrics"]["tstt"])

        # 4. Empty & disconnected graphs fail safely in run_qubo
        empty_net = _make_custom_graph([], [])
        self.assertEqual(run_qubo(empty_net, trips, max_steps=5)["status"], "empty_graph")

    def test_qubo_cga_and_dijkstra_fleet_reproducibility_and_failure_modes(self):
        trips = [{"id": 0, "origin": 1, "dest": 20}, {"id": 1, "origin": 2, "dest": 15}]
        qubo1 = run_qubo(self.network, trips, max_steps=12, seed=77)
        qubo2 = run_qubo(self.network, trips, max_steps=12, seed=77)
        self.assertEqual(qubo1["status"], "success")
        self.assertEqual(qubo1["metrics"], qubo2["metrics"])
        self.assertEqual(qubo1["metrics"]["valid_route_pct"], 100.0)

        cga1 = run_classical_ga(self.network, trips, pop_size=10, max_generations=10, seed=77)
        cga2 = run_classical_ga(self.network, trips, pop_size=10, max_generations=10, seed=77)
        self.assertEqual(cga1["status"], "success")
        self.assertEqual(cga1["metrics"], cga2["metrics"])
        self.assertEqual(cga1["metrics"]["valid_route_pct"], 100.0)

        dijk = run_dijkstra(self.network, trips)
        self.assertEqual(dijk["metrics"]["valid_route_pct"], 100.0)

        bad_trips = [{"id": 0, "origin": 1, "dest": 999}]
        self.assertEqual(run_qubo(self.network, bad_trips, max_steps=5)["status"], "no_path_found")
        self.assertEqual(run_classical_ga(self.network, bad_trips, pop_size=6, max_generations=5)["status"], "no_path_found")

    def test_bpr_and_traffic_simulator_calculations(self):
        self.assertAlmostEqual(calculate_bpr_latency(10.0, 0.0, 100.0), 10.0, places=5)
        self.assertAlmostEqual(calculate_bpr_latency(10.0, 100.0, 100.0), 11.5, places=5)
        self.assertEqual(classify_congestion_level(0.5), "low")
        self.assertEqual(classify_congestion_level(0.75), "moderate")
        self.assertEqual(classify_congestion_level(1.0), "high")
        self.assertEqual(classify_congestion_level(1.3), "severe")

        sim_peak = TrafficSimulator(time_of_day=8.5, weather="storm")
        sim_night = TrafficSimulator(time_of_day=2.0, weather="clear")
        peak_res = sim_peak.simulate_network_flow(self.network)
        night_res = sim_night.simulate_network_flow(self.network)
        self.assertGreater(
            peak_res["edge_metrics"]["1-2"]["travel_time_mins"],
            night_res["edge_metrics"]["1-2"]["travel_time_mins"],
        )


if __name__ == "__main__":
    unittest.main()
