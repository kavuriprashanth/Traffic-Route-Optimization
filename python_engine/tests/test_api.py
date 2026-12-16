"""
Integration tests for FastAPI REST API endpoints using FastAPI TestClient.
Covers valid contracts, invalid input HTTP status codes, incident syncing, benchmark, and estimation validation.
"""
import unittest
from fastapi.testclient import TestClient

from api.main import app, active_network, traffic_simulator


class TestAPI(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app)
        active_network.incidents.clear()
        traffic_simulator.incidents.clear()
        active_network.clear_cache()

    def test_root_and_health_endpoints(self):
        root_res = self.client.get("/")
        self.assertEqual(root_res.status_code, 200)
        self.assertEqual(root_res.json()["status"], "online")

        health_res = self.client.get("/health")
        self.assertEqual(health_res.status_code, 200)
        health = health_res.json()
        self.assertEqual(health["status"], "healthy")
        self.assertEqual(health["nodes_count"], 24)
        self.assertEqual(health["links_count"], 68)

    def test_traffic_network_endpoint(self):
        res = self.client.get("/traffic/network")
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertEqual(data["data_mode"], "simulated")
        self.assertEqual(len(data["nodes"]), 24)
        self.assertEqual(len(data["links"]), 68)
        self.assertIn("simulation", data)

    def test_route_optimize_valid_and_invalid_inputs(self):
        valid_payload = {
            "origin": "1",
            "destination": "20",
            "algorithm": "ALL",
            "seed": 42,
            "weights": {
                "timeWeight": 0.4,
                "congestionWeight": 0.3,
                "distanceWeight": 0.1,
                "fuelWeight": 0.1,
                "emissionsWeight": 0.1
            }
        }
        res = self.client.post("/routes/optimize", json=valid_payload)
        self.assertEqual(res.status_code, 200)
        data = res.json()
        for algo in ("DIJKSTRA", "ASTAR", "QGA", "QUBO"):
            self.assertIn(algo, data["comparison"])
        self.assertAlmostEqual(
            data["comparison"]["DIJKSTRA"]["travelTimeMins"],
            data["comparison"]["ASTAR"]["travelTimeMins"],
            places=4,
        )

        # Invalid origin must fail explicitly with 400
        bad_orig = self.client.post("/routes/optimize", json={"origin": "999", "destination": "20"})
        self.assertEqual(bad_orig.status_code, 400)

        # Invalid destination must fail explicitly with 400
        bad_dest = self.client.post("/routes/optimize", json={"origin": "1", "destination": "invalid_node"})
        self.assertEqual(bad_dest.status_code, 400)

        # Unsupported algorithm must return 400
        bad_algo = self.client.post("/routes/optimize", json={"origin": "1", "destination": "20", "algorithm": "UNKNOWN"})
        self.assertEqual(bad_algo.status_code, 400)

        # Invalid weight (> 1.0) must return 422 Pydantic validation error
        bad_weight = self.client.post(
            "/routes/optimize",
            json={"origin": "1", "destination": "20", "weights": {"timeWeight": 5.0}},
        )
        self.assertEqual(bad_weight.status_code, 422)

    def test_incident_toggle_and_validation(self):
        # Non-existent link must return 404
        missing_res = self.client.post("/incidents/toggle", json={"link_id": "nonexistent-999"})
        self.assertEqual(missing_res.status_code, 404)

        # Valid link toggles injected -> cleared and reflects in /traffic/network
        inj = self.client.post("/incidents/toggle", json={"link_id": "1-3", "capacity_multiplier": 0.2})
        self.assertEqual(inj.status_code, 200)
        self.assertEqual(inj.json()["status"], "injected")
        net_after = self.client.get("/traffic/network").json()
        self.assertIn("1-3", net_after["incidents"])

        clr = self.client.post("/incidents/toggle", json={"link_id": "1-3"})
        self.assertEqual(clr.status_code, 200)
        self.assertEqual(clr.json()["status"], "cleared")
        self.assertNotIn("1-3", clr.json()["active_incidents"])

    def test_benchmark_and_prediction_validation(self):
        bench = self.client.post("/benchmark/run", json={"num_vehicles": 25, "max_steps": 10, "pop_size": 10, "seed": 42})
        self.assertEqual(bench.status_code, 200)
        results = bench.json()["results"]
        self.assertEqual(len(results), 4)
        for item in results:
            self.assertEqual(item["metrics"]["valid_route_pct"], 100.0)

        bad_bench = self.client.post("/benchmark/run", json={"num_vehicles": 1})
        self.assertEqual(bad_bench.status_code, 422)

        pred = self.client.post(
            "/ml/predict",
            json={"distance": 4.0, "speed_limit": 60.0, "capacity": 2000.0, "time_of_day": 8.5},
        )
        self.assertEqual(pred.status_code, 200)
        pred_data = pred.json()
        self.assertEqual(pred_data["estimation_method"], "deterministic_bpr_peak_heuristic")
        self.assertTrue(pred_data["is_peak"])

        bad_pred = self.client.post("/ml/predict", json={"distance": -5.0})
        self.assertEqual(bad_pred.status_code, 422)


if __name__ == "__main__":
    unittest.main()
