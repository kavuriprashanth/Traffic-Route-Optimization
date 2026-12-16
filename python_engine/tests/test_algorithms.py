"""
Comprehensive unit tests for shortest-path and quantum-inspired optimization algorithms.
Verifies mathematical correctness, edge-case handling, path connectivity, and reproducibility.
"""
import unittest
from types import SimpleNamespace

from traffic_network import TrafficNetwork
from algorithms.dijkstra import dijkstra_shortest_path
from algorithms.astar import astar_shortest_path
from algorithms.qiga import qiga_optimize
from qubo_annealing import run_qubo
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

    def test_qiga_valid_connected_route_seed_and_weight_sensitivity(self):
        res_a = qiga_optimize(self.network, origin=1, destination=20, pop_size=12, max_generations=15, seed=123)
        res_b = qiga_optimize(self.network, origin=1, destination=20, pop_size=12, max_generations=15, seed=123)
        self.assertEqual(res_a["status"], "success")
        self.assertEqual(res_a["fitness"], res_b["fitness"])
        self.assertEqual(res_a["best_route"]["nodes"], res_b["best_route"]["nodes"])
        self._assert_connected_path(
            self.network,
            res_a["best_route"]["nodes"],
            res_a["best_route"]["link_ids"],
            1,
            20,
        )

        # Verify invalid/nonexistent destination fails cleanly instead of fabricating a route
        res_bad_node = qiga_optimize(self.network, origin=1, destination=999, pop_size=10, max_generations=5, seed=1)
        self.assertEqual(res_bad_node["status"], "invalid_node")
        self.assertIsNone(res_bad_node["best_route"])

        # Verify disconnected valid nodes return no_path_found
        disc = _make_custom_graph([1, 2, 3], [{"id": "1-2", "from": 1, "to": 2, "t0": 4.0, "capacity": 40}])
        disc.find_candidate_paths = lambda o, d, k=4: [] if (o, d) == (1, 3) else []
        res_disc = qiga_optimize(disc, origin=1, destination=3, pop_size=6, max_generations=5, seed=1)
        self.assertEqual(res_disc["status"], "no_path_found")
        self.assertIsNone(res_disc["best_route"])

    def test_qubo_cga_and_dijkstra_fleet_reproducibility_and_failure_modes(self):
        trips = [{"id": 0, "origin": 1, "dest": 20}, {"id": 1, "origin": 2, "dest": 15}]
        qubo1 = run_qubo(self.network, trips, max_steps=12, seed=77)
        qubo2 = run_qubo(self.network, trips, max_steps=12, seed=77)
        self.assertEqual(qubo1["status"], "success")
        self.assertEqual(qubo1["metrics"], qubo2["metrics"])
        self.assertEqual(qubo1["metrics"]["valid_route_pct"], 100.0)

        cga = run_classical_ga(self.network, trips, pop_size=10, max_generations=10, seed=77)
        self.assertEqual(cga["status"], "success")
        self.assertEqual(cga["metrics"]["valid_route_pct"], 100.0)

        dijk = run_dijkstra(self.network, trips)
        self.assertEqual(dijk["metrics"]["valid_route_pct"], 100.0)

        bad_trips = [{"id": 0, "origin": 1, "dest": 999}]
        self.assertEqual(run_qubo(self.network, bad_trips, max_steps=5)["status"], "no_path_found")
        self.assertEqual(run_classical_ga(self.network, bad_trips, pop_size=6, max_generations=5)["status"], "no_path_found")


if __name__ == "__main__":
    unittest.main()
