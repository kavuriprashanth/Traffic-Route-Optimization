"""Disk-only loader for Meridian's shared road networks.

No runtime network calls and no OSMnx dependency at API runtime.
Supports:
- ``"sioux_falls"``: official TNTP 24-node, 76-link benchmark (``coordinate_system="schematic"``)
- ``"hyderabad"``: prebuilt OSMnx arterial graph (``coordinate_system="wgs84"``)
"""

from __future__ import annotations

import gzip
import json
from functools import lru_cache
from pathlib import Path
from typing import Any

from graph.models import HubRef, LinkData, NodeData, RoadNetwork
from graph.tntp_parser import load_sioux_falls_tntp

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
TNTP_DIR = DATA_DIR / "tntp"
HYDERABAD_GRAPH_PATH = DATA_DIR / "hyderabad_graph.json.gz"

SUPPORTED_NETWORKS = ("sioux_falls", "hyderabad")


def load_hyderabad_graph(path: Path = HYDERABAD_GRAPH_PATH) -> RoadNetwork:
    """Load the prebuilt gzipped Hyderabad road graph from disk."""
    if not path.exists():
        raise FileNotFoundError(
            f"Prebuilt Hyderabad graph not found at {path}. "
            "Run `python -m graph.build_hyderabad_graph` offline to generate it."
        )

    with gzip.open(path, "rt", encoding="utf-8") as fh:
        payload: dict[str, Any] = json.load(fh)

    nodes: dict[str, NodeData] = {}
    for entry in payload["nodes"]:
        nid = str(entry["id"])
        nodes[nid] = NodeData(
            id=nid,
            x=float(entry["lng"]),
            y=float(entry["lat"]),
            label=entry.get("label"),
            is_zone=False,
            metadata={"coordinate_system": "wgs84"},
        )

    links: list[LinkData] = []
    for entry in payload["edges"]:
        geom = entry.get("geometry") or []
        links.append(
            LinkData(
                id=str(entry["id"]),
                from_node=str(entry["from"]),
                to_node=str(entry["to"]),
                length_km=float(entry["length_km"]),
                free_flow_time_min=float(entry["free_flow_time_min"]),
                capacity=float(entry["capacity"]),
                bpr_b=float(entry.get("bpr_b", 0.15)),
                bpr_power=float(entry.get("bpr_power", 4.0)),
                speed_kmh=float(entry["speed_kmh"]) if entry.get("speed_kmh") is not None else None,
                toll=float(entry.get("toll", 0.0)),
                link_type=entry.get("highway", "arterial"),
                name=entry.get("name"),
                highway=entry.get("highway"),
                geometry=[[float(lat), float(lng)] for lat, lng in geom],
                metadata={
                    "lanes": entry.get("lanes"),
                    "oneway": entry.get("oneway"),
                    "osmid": entry.get("osmid"),
                },
            )
        )

    hubs = [
        HubRef(
            id=str(hub["id"]),
            name=str(hub["name"]),
            short_name=str(hub["short_name"]),
            hub_type=str(hub["type"]),
            lat=float(hub["lat"]),
            lng=float(hub["lng"]),
            node_id=str(hub["node_id"]),
            snap_distance_m=float(hub["snap_distance_m"]),
        )
        for hub in payload.get("hubs", [])
    ]

    metadata = dict(payload.get("metadata", {}))
    metadata["artifact_file"] = path.name
    metadata["artifact_size_bytes"] = path.stat().st_size

    return RoadNetwork(
        network_id="hyderabad",
        name=str(payload.get("name", "Hyderabad Arterial Network")),
        coordinate_system="wgs84",
        nodes=nodes,
        links=links,
        hubs=hubs,
        metadata=metadata,
    )


@lru_cache(maxsize=4)
def load_network(network_id: str) -> RoadNetwork:
    """Load and cache one of Meridian's supported road networks."""
    key = network_id.strip().lower()
    if key == "sioux_falls":
        return load_sioux_falls_tntp(TNTP_DIR)
    if key == "hyderabad":
        return load_hyderabad_graph(HYDERABAD_GRAPH_PATH)
    raise ValueError(
        f"Unsupported network_id {network_id!r}. Expected one of {SUPPORTED_NETWORKS}."
    )
