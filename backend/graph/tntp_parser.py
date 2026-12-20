"""Parser for TransportationNetworks (TNTP) benchmark files.

Parses:
- ``*_net.tntp`` (metadata + directed links with per-link ``b`` and ``power``)
- ``*_node.tntp`` (schematic node X, Y coordinates; NOT tagged as WGS84 lat/lon)
- ``*_trips.tntp`` (OD demand matrix + ``<TOTAL OD FLOW>`` header verification)
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from graph.models import LinkData, NodeData, RoadNetwork

_META_RE = re.compile(r"^\s*<([^>]+)>\s*(.*?)\s*$")
_ORIGIN_RE = re.compile(r"^\s*Origin\s+(\d+)\s*$", re.IGNORECASE)
_PAIR_RE = re.compile(r"(\d+)\s*:\s*([+-]?\d+(?:\.\d+)?(?:[eE][+-]?\d+)?)")


def _parse_metadata(lines: list[str]) -> tuple[dict[str, str], int]:
    meta: dict[str, str] = {}
    body_start = 0
    for idx, line in enumerate(lines):
        match = _META_RE.match(line)
        if not match:
            continue
        key = match.group(1).strip().upper()
        value = match.group(2).strip()
        if key == "END OF METADATA":
            body_start = idx + 1
            break
        meta[key] = value
    return meta, body_start


def parse_tntp_nodes(node_path: Path, num_zones: int = 0) -> dict[str, NodeData]:
    """Parse TNTP node file into schematic ``NodeData`` entries."""
    nodes: dict[str, NodeData] = {}
    text = node_path.read_text(encoding="utf-8")
    for raw_line in text.splitlines():
        line = raw_line.strip().rstrip(";").strip()
        if not line or line.lower().startswith("node") or line.startswith("~"):
            continue
        parts = line.split()
        if len(parts) < 3:
            continue
        node_id = str(int(parts[0]))
        x = float(parts[1])
        y = float(parts[2])
        nodes[node_id] = NodeData(
            id=node_id,
            x=x,
            y=y,
            label=f"N{node_id}",
            is_zone=(int(node_id) <= num_zones) if num_zones > 0 else False,
            metadata={"coordinate_system": "schematic", "source": node_path.name},
        )
    return nodes


def parse_tntp_links(net_path: Path) -> tuple[dict[str, str], list[LinkData]]:
    """Parse TNTP network file preserving each link's own BPR ``b`` and ``power``."""
    lines = net_path.read_text(encoding="utf-8").splitlines()
    meta, body_start = _parse_metadata(lines)

    links: list[LinkData] = []
    for raw_line in lines[body_start:]:
        line = raw_line.strip()
        if not line or line.startswith("~"):
            continue
        cleaned = line.rstrip(";").strip()
        if not cleaned:
            continue
        parts = cleaned.split()
        if len(parts) < 10:
            raise ValueError(f"Unexpected TNTP link row in {net_path.name}: {raw_line!r}")

        init_node = str(int(parts[0]))
        term_node = str(int(parts[1]))
        capacity = float(parts[2])
        length = float(parts[3])
        free_flow_time = float(parts[4])
        bpr_b = float(parts[5])
        bpr_power = float(parts[6])
        speed = float(parts[7])
        toll = float(parts[8])
        link_type = int(float(parts[9]))

        links.append(
            LinkData(
                id=f"{init_node}-{term_node}",
                from_node=init_node,
                to_node=term_node,
                length_km=length,
                free_flow_time_min=free_flow_time,
                capacity=capacity,
                bpr_b=bpr_b,
                bpr_power=bpr_power,
                speed_kmh=speed if speed > 0 else None,
                toll=toll,
                link_type=link_type,
                metadata={"source": net_path.name, "length_unit": "tntp_abstract"},
            )
        )

    expected_links = meta.get("NUMBER OF LINKS")
    if expected_links is not None and len(links) != int(expected_links):
        raise ValueError(
            f"TNTP link count mismatch in {net_path.name}: "
            f"parsed {len(links)}, header declares {expected_links}"
        )

    return meta, links


def parse_tntp_trips(
    trips_path: Path,
) -> tuple[dict[str, str], dict[tuple[str, str], float], float]:
    """Parse TNTP OD trip matrix and verify parsed sum against header ``<TOTAL OD FLOW>``."""
    lines = trips_path.read_text(encoding="utf-8").splitlines()
    meta, body_start = _parse_metadata(lines)

    od_demand: dict[tuple[str, str], float] = {}
    current_origin: str | None = None

    for raw_line in lines[body_start:]:
        line = raw_line.strip()
        if not line:
            continue
        origin_match = _ORIGIN_RE.match(line)
        if origin_match:
            current_origin = str(int(origin_match.group(1)))
            continue
        if current_origin is None:
            continue
        for dest_str, flow_str in _PAIR_RE.findall(line):
            dest = str(int(dest_str))
            flow = float(flow_str)
            if flow > 0.0:
                od_demand[(current_origin, dest)] = flow

    parsed_total = sum(od_demand.values())
    if "TOTAL OD FLOW" in meta:
        header_total = float(meta["TOTAL OD FLOW"])
        if abs(parsed_total - header_total) > 1e-3:
            raise ValueError(
                f"TNTP OD demand mismatch in {trips_path.name}: "
                f"parsed {parsed_total}, header declares {header_total}"
            )
    else:
        header_total = parsed_total

    return meta, od_demand, header_total


def load_sioux_falls_tntp(tntp_dir: Path) -> RoadNetwork:
    """Load the official Sioux Falls TNTP benchmark network as a schematic RoadNetwork."""
    net_path = tntp_dir / "SiouxFalls_net.tntp"
    node_path = tntp_dir / "SiouxFalls_node.tntp"
    trips_path = tntp_dir / "SiouxFalls_trips.tntp"

    net_meta, links = parse_tntp_links(net_path)
    num_zones = int(net_meta.get("NUMBER OF ZONES", "0"))
    num_nodes = int(net_meta.get("NUMBER OF NODES", "0"))
    nodes = parse_tntp_nodes(node_path, num_zones=num_zones)

    if num_nodes and len(nodes) != num_nodes:
        raise ValueError(
            f"TNTP node count mismatch: parsed {len(nodes)}, header declares {num_nodes}"
        )

    trips_meta, od_demand, header_total = parse_tntp_trips(trips_path)

    metadata: dict[str, Any] = {
        "source": "bstabler/TransportationNetworks (SiouxFalls)",
        "num_zones": num_zones,
        "first_thru_node": int(net_meta.get("FIRST THRU NODE", "1")),
        "header_total_od_flow": header_total,
        "trips_zones": int(trips_meta.get("NUMBER OF ZONES", str(num_zones))),
        "note": (
            "Node coordinates from SiouxFalls_node.tntp are stored strictly as a schematic "
            "diagram layout (coordinate_system='schematic') and must not be plotted on a map."
        ),
    }

    return RoadNetwork(
        network_id="sioux_falls",
        name="Sioux Falls (TNTP)",
        coordinate_system="schematic",
        nodes=nodes,
        links=links,
        od_demand=od_demand,
        header_total_demand=header_total,
        metadata=metadata,
    )
