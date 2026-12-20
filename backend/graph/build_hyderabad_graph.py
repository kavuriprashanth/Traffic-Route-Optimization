"""OFFLINE road-graph builder for Hyderabad corridors using OSMnx.

Downloads drivable arterial/collector roads from OpenStreetMap via Overpass
(with an automatic 2x2 tiled fallback if a single query times out), preserves
intersections and simplified curved road geometry, estimates lane-based hourly
capacities, extracts the largest strongly connected component, snaps the 16
Hyderabad corridor hubs, and writes ``backend/data/hyderabad_graph.json.gz``.

Run offline only (API runtime loads the prebuilt file via ``graph.loader``):
    cd backend && python -m graph.build_hyderabad_graph
"""

from __future__ import annotations

import gzip
import json
import math
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import networkx as nx
import osmnx as ox
from shapely.geometry import LineString

# Bounding box from repository data/osm/README.md: (west, south, east, north)
HYDERABAD_BBOX = (78.30, 17.30, 78.55, 17.55)
OUTPUT_PATH = Path(__file__).resolve().parent.parent / "data" / "hyderabad_graph.json.gz"
SIZE_BUDGET_BYTES = 15 * 1024 * 1024

HIGHWAY_FILTER = (
    '["highway"~"motorway|trunk|primary|secondary|tertiary|'
    'motorway_link|trunk_link|primary_link|secondary_link|tertiary_link"]'
)

# Urban arterial defaults (km/h) used when OSM maxspeed is missing.
DEFAULT_SPEEDS_KMH: dict[str, float] = {
    "motorway": 80.0,
    "motorway_link": 50.0,
    "trunk": 60.0,
    "trunk_link": 40.0,
    "primary": 50.0,
    "primary_link": 35.0,
    "secondary": 40.0,
    "secondary_link": 30.0,
    "tertiary": 35.0,
    "tertiary_link": 25.0,
}

# Simulated hourly capacity per lane (veh/h/lane) and default directional lane count.
CAPACITY_SPEC: dict[str, tuple[float, int]] = {
    "motorway": (1800.0, 3),
    "motorway_link": (1200.0, 1),
    "trunk": (1400.0, 2),
    "trunk_link": (1000.0, 1),
    "primary": (1100.0, 2),
    "primary_link": (850.0, 1),
    "secondary": (850.0, 2),
    "secondary_link": (650.0, 1),
    "tertiary": (650.0, 1),
    "tertiary_link": (500.0, 1),
}

# 16 Hyderabad corridor hubs preserved from the original repository hyderabadGeoData.
HYDERABAD_HUBS: list[dict[str, Any]] = [
    {
        "id": "gachibowli",
        "name": "Gachibowli, Hyderabad",
        "short_name": "Gachibowli",
        "type": "Financial & IT Hub",
        "lat": 17.4401,
        "lng": 78.3489,
    },
    {
        "id": "secunderabad",
        "name": "Secunderabad Junction, Hyderabad",
        "short_name": "Secunderabad",
        "type": "Railway Terminal & Cantonment",
        "lat": 17.4399,
        "lng": 78.4983,
    },
    {
        "id": "hitec_city",
        "name": "HITEC City (Cyber Towers), Hyderabad",
        "short_name": "HITEC City",
        "type": "Technology District",
        "lat": 17.4504,
        "lng": 78.3808,
    },
    {
        "id": "jubilee_hills",
        "name": "Jubilee Hills Check Post, Hyderabad",
        "short_name": "Jubilee Hills",
        "type": "Urban Arterial Junction",
        "lat": 17.4319,
        "lng": 78.4073,
    },
    {
        "id": "banjara_hills",
        "name": "Banjara Hills (Road No. 12), Hyderabad",
        "short_name": "Banjara Hills",
        "type": "Commercial & Residential Center",
        "lat": 17.4156,
        "lng": 78.4350,
    },
    {
        "id": "begumpet",
        "name": "Begumpet Airport Flyover, Hyderabad",
        "short_name": "Begumpet",
        "type": "Transit Corridor",
        "lat": 17.4441,
        "lng": 78.4682,
    },
    {
        "id": "panjagutta",
        "name": "Panjagutta Circle, Hyderabad",
        "short_name": "Panjagutta",
        "type": "Central Junction",
        "lat": 17.4256,
        "lng": 78.4513,
    },
    {
        "id": "mehdipatnam",
        "name": "Mehdipatnam Junction, Hyderabad",
        "short_name": "Mehdipatnam",
        "type": "Intermodal Bus Terminal",
        "lat": 17.3916,
        "lng": 78.4418,
    },
    {
        "id": "charminar",
        "name": "Charminar (Old City), Hyderabad",
        "short_name": "Charminar",
        "type": "Historical Heritage Zone",
        "lat": 17.3616,
        "lng": 78.4747,
    },
    {
        "id": "miyapur",
        "name": "Miyapur Metro Terminal, Hyderabad",
        "short_name": "Miyapur",
        "type": "North-West Transit Hub",
        "lat": 17.4968,
        "lng": 78.3548,
    },
    {
        "id": "kukatpally",
        "name": "Kukatpally Y-Junction, Hyderabad",
        "short_name": "Kukatpally",
        "type": "Commercial Corridor",
        "lat": 17.4875,
        "lng": 78.4089,
    },
    {
        "id": "balanagar",
        "name": "Balanagar Crossroads, Hyderabad",
        "short_name": "Balanagar",
        "type": "Industrial Arterial",
        "lat": 17.4705,
        "lng": 78.4485,
    },
    {
        "id": "bowenpally",
        "name": "Bowenpally Check Post, Hyderabad",
        "short_name": "Bowenpally",
        "type": "North Gateway Junction",
        "lat": 17.4789,
        "lng": 78.4836,
    },
    {
        "id": "tank_bund",
        "name": "Tank Bund (Hussain Sagar), Hyderabad",
        "short_name": "Tank Bund",
        "type": "Lake Arterial Road",
        "lat": 17.4239,
        "lng": 78.4738,
    },
    {
        "id": "paradise",
        "name": "Paradise Circle, Secunderabad",
        "short_name": "Paradise",
        "type": "Core Secunderabad Hub",
        "lat": 17.4428,
        "lng": 78.4877,
    },
    {
        "id": "nanakramguda",
        "name": "Nanakramguda Financial District, Hyderabad",
        "short_name": "Nanakramguda",
        "type": "ORR Outer Interchange",
        "lat": 17.4172,
        "lng": 78.3438,
    },
]


def _haversine_m(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    earth_r_m = 6_371_000.0
    d_lat = math.radians(lat2 - lat1)
    d_lng = math.radians(lng2 - lng1)
    a = (
        math.sin(d_lat / 2.0) ** 2
        + math.cos(math.radians(lat1))
        * math.cos(math.radians(lat2))
        * math.sin(d_lng / 2.0) ** 2
    )
    return 2.0 * earth_r_m * math.atan2(math.sqrt(a), math.sqrt(max(1.0 - a, 0.0)))


def _first_str(value: Any) -> str | None:
    if value is None:
        return None
    if isinstance(value, list):
        return str(value[0]) if value else None
    return str(value)


def _parse_lanes(raw_lanes: Any, default_lanes: int, oneway: bool) -> int:
    text = _first_str(raw_lanes)
    if text:
        try:
            total = int(round(float(text.split(";")[0].strip())))
            if total > 0:
                if oneway:
                    return max(1, min(total, 6))
                return max(1, min(math.ceil(total / 2), 6))
        except ValueError:
            pass
    return default_lanes


def _fetch_graph_with_tiled_fallback(
    bbox: tuple[float, float, float, float],
) -> tuple[nx.MultiDiGraph, str]:
    ox.settings.use_cache = True
    ox.settings.cache_folder = str(OUTPUT_PATH.parent / "raw" / "osmnx_cache")
    ox.settings.requests_timeout = 90
    ox.settings.overpass_rate_limit = True

    try:
        print(f"Fetching Hyderabad arterial graph for bbox {bbox}...")
        graph = ox.graph_from_bbox(
            bbox=bbox,
            network_type="drive",
            simplify=True,
            retain_all=True,
            truncate_by_edge=True,
            custom_filter=HIGHWAY_FILTER,
        )
        return graph, "single_bbox"
    except Exception as exc:
        print(f"Single bbox query failed ({exc}); retrying as 2x2 overlapping tiles...")

    west, south, east, north = bbox
    mid_lng = (west + east) / 2.0
    mid_lat = (south + north) / 2.0
    pad = 0.005

    tiles = [
        (west, south, mid_lng + pad, mid_lat + pad),
        (mid_lng - pad, south, east, mid_lat + pad),
        (west, mid_lat - pad, mid_lng + pad, north),
        (mid_lng - pad, mid_lat - pad, east, north),
    ]

    tile_graphs: list[nx.MultiDiGraph] = []
    for idx, tile in enumerate(tiles, start=1):
        print(f"  Fetching tile {idx}/4: {tile}")
        tg = ox.graph_from_bbox(
            bbox=tile,
            network_type="drive",
            simplify=True,
            retain_all=True,
            truncate_by_edge=True,
            custom_filter=HIGHWAY_FILTER,
        )
        tile_graphs.append(tg)
        time.sleep(1.0)

    composed = nx.compose_all(tile_graphs)
    return composed, "tiled_2x2"


def _simplify_edge_geometry(
    data: dict[str, Any],
    u_data: dict[str, Any],
    v_data: dict[str, Any],
) -> list[list[float]]:
    geom = data.get("geometry")
    if isinstance(geom, LineString):
        simplified = geom.simplify(0.00005, preserve_topology=False)
        coords = list(simplified.coords)
    else:
        coords = [(u_data["x"], u_data["y"]), (v_data["x"], v_data["y"])]

    if len(coords) < 2:
        coords = [(u_data["x"], u_data["y"]), (v_data["x"], v_data["y"])]

    return [[round(float(lat), 5), round(float(lng), 5)] for lng, lat in coords]


def build_hyderabad_graph(output_path: Path = OUTPUT_PATH) -> dict[str, Any]:
    raw_graph, fetch_strategy = _fetch_graph_with_tiled_fallback(HYDERABAD_BBOX)

    # Impute missing speeds and free-flow travel times (in seconds) using OSMnx.
    raw_graph = ox.routing.add_edge_speeds(
        raw_graph,
        hwy_speeds=DEFAULT_SPEEDS_KMH,
        fallback=35.0,
    )
    raw_graph = ox.routing.add_edge_travel_times(raw_graph)

    # Convert to simple DiGraph keeping the fastest edge between any (u, v) pair.
    simple = nx.DiGraph()
    for nid, ndata in raw_graph.nodes(data=True):
        simple.add_node(nid, x=float(ndata["x"]), y=float(ndata["y"]))

    for u, v, data in raw_graph.edges(data=True):
        if u == v:
            continue
        length_m = float(data.get("length", 0.0) or 0.0)
        if length_m <= 0.0:
            continue
        speed_kmh = max(float(data.get("speed_kph", 35.0) or 35.0), 10.0)
        travel_time_s = float(data.get("travel_time", (length_m / 1000.0) / speed_kmh * 3600.0))
        if travel_time_s <= 0.0:
            continue

        if simple.has_edge(u, v) and simple[u][v]["travel_time_s"] <= travel_time_s:
            continue

        highway = _first_str(data.get("highway")) or "tertiary"
        oneway = bool(data.get("oneway", False))
        cap_per_lane, default_lanes = CAPACITY_SPEC.get(highway, (650.0, 1))
        lanes = _parse_lanes(data.get("lanes"), default_lanes, oneway)
        capacity = round(cap_per_lane * lanes, 1)
        geom = _simplify_edge_geometry(data, raw_graph.nodes[u], raw_graph.nodes[v])

        osmid_raw = data.get("osmid")
        osmid_val = osmid_raw[0] if isinstance(osmid_raw, list) and osmid_raw else osmid_raw

        simple.add_edge(
            u,
            v,
            length_km=round(length_m / 1000.0, 4),
            travel_time_s=travel_time_s,
            free_flow_time_min=round(travel_time_s / 60.0, 4),
            speed_kmh=round(speed_kmh, 1),
            capacity=capacity,
            lanes=lanes,
            oneway=oneway,
            highway=highway,
            name=_first_str(data.get("name")),
            osmid=str(osmid_val) if osmid_val is not None else None,
            geometry=geom,
        )

    # Keep the largest strongly connected component so every node pair is mutually reachable.
    largest_scc = max(nx.strongly_connected_components(simple), key=len)
    connected = simple.subgraph(largest_scc).copy()

    nodes_out = [
        {
            "id": str(nid),
            "lat": round(float(ndata["y"]), 5),
            "lng": round(float(ndata["x"]), 5),
        }
        for nid, ndata in sorted(connected.nodes(data=True), key=lambda item: str(item[0]))
    ]

    edges_out = []
    curved_count = 0
    for u, v, edata in sorted(
        connected.edges(data=True),
        key=lambda item: (str(item[0]), str(item[1])),
    ):
        geom = edata["geometry"]
        if len(geom) > 2:
            curved_count += 1
        edges_out.append(
            {
                "id": f"{u}-{v}",
                "from": str(u),
                "to": str(v),
                "length_km": edata["length_km"],
                "free_flow_time_min": edata["free_flow_time_min"],
                "speed_kmh": edata["speed_kmh"],
                "capacity": edata["capacity"],
                "bpr_b": 0.15,
                "bpr_power": 4.0,
                "lanes": edata["lanes"],
                "oneway": edata["oneway"],
                "highway": edata["highway"],
                "name": edata["name"],
                "osmid": edata["osmid"],
                "geometry": geom,
            }
        )

    # Snap the 16 Hyderabad corridor hubs onto the connected component.
    hubs_out = []
    for hub in HYDERABAD_HUBS:
        best_id = None
        best_dist = float("inf")
        for node in nodes_out:
            dist = _haversine_m(hub["lat"], hub["lng"], node["lat"], node["lng"])
            if dist < best_dist:
                best_dist = dist
                best_id = node["id"]
        hubs_out.append(
            {
                "id": hub["id"],
                "name": hub["name"],
                "short_name": hub["short_name"],
                "type": hub["type"],
                "lat": hub["lat"],
                "lng": hub["lng"],
                "node_id": best_id,
                "snap_distance_m": round(best_dist, 1),
            }
        )

    payload = {
        "name": "Hyderabad Arterial Network (OSMnx)",
        "coordinate_system": "wgs84",
        "metadata": {
            "source": "OpenStreetMap via OSMnx (© OpenStreetMap contributors, ODbL)",
            "bbox_wsen": list(HYDERABAD_BBOX),
            "highway_filter": HIGHWAY_FILTER,
            "fetch_strategy": fetch_strategy,
            "geometry_simplify_tolerance_deg": 0.00005,
            "osmnx_version": ox.__version__,
            "built_at_utc": datetime.now(timezone.utc).isoformat(),
            "curved_edge_count": curved_count,
            "capacity_model": "heuristic highway_class * directional_lanes (simulated)",
            "bpr_defaults_note": "OSM has no measured BPR parameters; defaults b=0.15, power=4.0",
        },
        "nodes": nodes_out,
        "edges": edges_out,
        "hubs": hubs_out,
    }

    output_path.parent.mkdir(parents=True, exist_ok=True)
    raw_json = json.dumps(payload, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    compressed = gzip.compress(raw_json, compresslevel=9)
    output_path.write_bytes(compressed)

    if len(compressed) > SIZE_BUDGET_BYTES:
        raise RuntimeError(
            f"Compressed Hyderabad graph exceeds 15 MB budget: "
            f"{len(compressed) / (1024 * 1024):.2f} MB"
        )

    stats = {
        "nodes": len(nodes_out),
        "edges": len(edges_out),
        "curved_edges": curved_count,
        "raw_bytes": len(raw_json),
        "gzip_bytes": len(compressed),
        "output_path": str(output_path),
    }
    print(
        f"Saved {stats['output_path']}: "
        f"{stats['nodes']} nodes, {stats['edges']} edges "
        f"({stats['curved_edges']} curved), "
        f"raw={stats['raw_bytes'] / 1024:.1f} KB, "
        f"gzip={stats['gzip_bytes'] / 1024:.1f} KB "
        f"({stats['gzip_bytes'] / (1024 * 1024):.2f} MB)"
    )
    return stats


if __name__ == "__main__":
    build_hyderabad_graph()
