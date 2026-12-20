"""Phase 1 data-layer verification tests.

Validates:
- Real TNTP Sioux Falls network (24 nodes, 76 links, schematic coordinates,
  per-link BPR b/power, connectivity, exact OD total matching header).
- Prebuilt compressed Hyderabad OSMnx graph (<= 15 MB, WGS84 coordinates,
  strong connectivity, positive attributes, preserved curved geometry,
  and all 16 Hyderabad corridor hubs snapped cleanly).
"""

from __future__ import annotations

import math

import pytest

from graph.bpr import bpr_integral, bpr_travel_time
from graph.loader import HYDERABAD_GRAPH_PATH, TNTP_DIR, load_network
from graph.models import LinkData
from graph.tntp_parser import parse_tntp_trips

MAX_HYDERABAD_FILE_BYTES = 15 * 1024 * 1024

# Exact link set from official SiouxFalls_net.tntp verifies 76 directed links
EXPECTED_SIOUX_FALLS_NODES = 24
EXPECTED_SIOUX_FALLS_LINKS = 76
EXPECTED_SIOUX_FALLS_ZONES = 24
EXPECTED_HYDERABAD_HUBS = 16


def test_sioux_falls_structure_and_schematic_flag() -> None:
    net = load_network("sioux_falls")

    assert net.coordinate_system == "schematic"
    assert net.is_geographic is False
    assert net.node_count == EXPECTED_SIOUX_FALLS_NODES
    assert net.link_count == EXPECTED_SIOUX_FALLS_LINKS
    assert net.metadata["num_zones"] == EXPECTED_SIOUX_FALLS_ZONES
    assert net.is_strongly_connected() is True

    # Every node has finite schematic x/y and NEVER exposes lat/lng map coordinates
    for node in net.nodes.values():
        assert math.isfinite(node.x)
        assert math.isfinite(node.y)
        assert node.lat is None
        assert node.lng is None

    # Every link has positive capacity, positive free-flow time, and parsed BPR b/power
    for link in net.links:
        assert link.capacity > 1000.0, f"Unexpectedly tiny TNTP capacity on {link.id}"
        assert link.free_flow_time_min > 0.0
        assert link.length_km > 0.0
        assert link.bpr_b == pytest.approx(0.15)
        assert link.bpr_power == pytest.approx(4.0)


def test_sioux_falls_demand_matches_tntp_header_exactly() -> None:
    net = load_network("sioux_falls")
    trips_meta, od_demand, header_total = parse_tntp_trips(TNTP_DIR / "SiouxFalls_trips.tntp")

    assert "TOTAL OD FLOW" in trips_meta
    declared = float(trips_meta["TOTAL OD FLOW"])
    assert header_total == pytest.approx(declared, abs=1e-6)
    assert sum(od_demand.values()) == pytest.approx(declared, abs=1e-6)
    assert net.total_demand == pytest.approx(declared, abs=1e-6)
    assert net.header_total_demand == pytest.approx(declared, abs=1e-6)
    assert all(flow > 0.0 for flow in net.od_demand.values())


def test_bpr_uses_per_link_b_and_power_not_global_defaults() -> None:
    custom_link = LinkData(
        id="test-1-2",
        from_node="1",
        to_node="2",
        length_km=2.0,
        free_flow_time_min=10.0,
        capacity=100.0,
        bpr_b=0.40,
        bpr_power=2.0,
    )
    # At v = C = 100: t(v) = 10 * (1 + 0.40 * 1^2) = 14.0 (NOT 11.5 from global 0.15/4)
    assert bpr_travel_time(custom_link, 100.0) == pytest.approx(14.0)
    # At v = 200 (v/C = 2): t(v) = 10 * (1 + 0.40 * 2^2) = 26.0
    assert bpr_travel_time(custom_link, 200.0) == pytest.approx(26.0)
    # With 50% incident multiplier, C_eff = 50 -> v/C = 2 at v = 100 -> 26.0
    assert bpr_travel_time(custom_link, 100.0, incident_multiplier=0.5) == pytest.approx(26.0)
    # Integral check: int_0^100 10 * (1 + 0.4*(w/100)^2) dw = 10 * (100 + 0.4*100/3)
    expected_integral = 10.0 * (100.0 + (0.40 / 3.0) * 100.0)
    assert bpr_integral(custom_link, 100.0) == pytest.approx(expected_integral)


def test_hyderabad_graph_artifact_and_integrity() -> None:
    assert HYDERABAD_GRAPH_PATH.exists()
    size_bytes = HYDERABAD_GRAPH_PATH.stat().st_size
    assert 0 < size_bytes <= MAX_HYDERABAD_FILE_BYTES, (
        f"hyderabad_graph.json.gz exceeds 15 MB budget: {size_bytes} bytes"
    )

    net = load_network("hyderabad")
    assert net.coordinate_system == "wgs84"
    assert net.is_geographic is True
    assert net.node_count > 500
    assert net.link_count > 1000
    assert net.is_strongly_connected() is True

    # Coordinates stay within buffered Hyderabad bounding box
    for node in net.nodes.values():
        assert node.lat is not None and 17.25 <= node.lat <= 17.60
        assert node.lng is not None and 78.25 <= node.lng <= 78.60

    # Positive physical attributes and preserved curved multi-vertex geometry
    curved_edges = 0
    for link in net.links:
        assert link.length_km > 0.0
        assert link.free_flow_time_min > 0.0
        assert link.capacity > 0.0
        assert link.bpr_b > 0.0
        assert link.bpr_power > 0.0
        assert len(link.geometry) >= 2
        if len(link.geometry) > 2:
            curved_edges += 1
        for lat, lng in link.geometry:
            assert 17.25 <= lat <= 17.60
            assert 78.25 <= lng <= 78.60

    assert curved_edges > 100, "Expected OSMnx simplification to preserve curved road geometries"

    # All 16 Hyderabad hubs snap cleanly onto connected graph nodes
    assert len(net.hubs) == EXPECTED_HYDERABAD_HUBS
    for hub in net.hubs:
        assert hub.node_id in net.nodes
        assert hub.snap_distance_m < 1500.0, (
            f"Hub {hub.id} snapped too far: {hub.snap_distance_m} m"
        )


def test_unknown_network_raises_value_error() -> None:
    with pytest.raises(ValueError, match="Unsupported network_id"):
        load_network("atlantis")
