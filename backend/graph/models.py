"""Unified shared road network model for Meridian (Navigate + Lab).

Both the schematic Sioux Falls TNTP benchmark network and the WGS84 Hyderabad
OSMnx road graph share this single data representation backed by NetworkX.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Literal

import networkx as nx

CoordinateSystem = Literal["schematic", "wgs84"]


@dataclass(slots=True)
class NodeData:
    """A graph node (intersection or TNTP zone centroid)."""

    id: str
    x: float
    y: float
    label: str | None = None
    is_zone: bool = False
    metadata: dict[str, Any] = field(default_factory=dict)

    @property
    def lat(self) -> float | None:
        """Return latitude only when populated on a geographic node."""
        return self.y if self.metadata.get("coordinate_system") == "wgs84" else None

    @property
    def lng(self) -> float | None:
        """Return longitude only when populated on a geographic node."""
        return self.x if self.metadata.get("coordinate_system") == "wgs84" else None


@dataclass(slots=True)
class LinkData:
    """A directed road segment with per-link BPR parameters."""

    id: str
    from_node: str
    to_node: str
    length_km: float
    free_flow_time_min: float
    capacity: float
    bpr_b: float
    bpr_power: float
    speed_kmh: float | None = None
    toll: float = 0.0
    link_type: str | int = 1
    name: str | None = None
    highway: str | None = None
    geometry: list[list[float]] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(slots=True)
class HubRef:
    """Named corridor landmark snapped to a node in a WGS84 road graph."""

    id: str
    name: str
    short_name: str
    hub_type: str
    lat: float
    lng: float
    node_id: str
    snap_distance_m: float


class RoadNetwork:
    """Shared directed graph container used by routing, simulation, and solvers."""

    def __init__(
        self,
        *,
        network_id: str,
        name: str,
        coordinate_system: CoordinateSystem,
        nodes: dict[str, NodeData],
        links: list[LinkData],
        od_demand: dict[tuple[str, str], float] | None = None,
        header_total_demand: float | None = None,
        hubs: list[HubRef] | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> None:
        self.id = network_id
        self.name = name
        self.coordinate_system: CoordinateSystem = coordinate_system
        self.nodes: dict[str, NodeData] = nodes
        self.links: list[LinkData] = links
        self.link_map: dict[str, LinkData] = {lnk.id: lnk for lnk in links}
        self.od_demand: dict[tuple[str, str], float] = od_demand or {}
        self.header_total_demand: float | None = header_total_demand
        self.hubs: list[HubRef] = hubs or []
        self.metadata: dict[str, Any] = metadata or {}

        # Build directed graph (simple DiGraph; parallel OSM edges keep lowest free-flow time
        # during offline build so link_id <-> (from_node, to_node) remains unambiguous here).
        self.graph = nx.DiGraph()
        for node_id, node in nodes.items():
            node.metadata.setdefault("coordinate_system", coordinate_system)
            self.graph.add_node(node_id, x=node.x, y=node.y, label=node.label)

        self.adj: dict[str, list[LinkData]] = {node_id: [] for node_id in nodes}
        for lnk in links:
            if lnk.from_node not in self.nodes or lnk.to_node not in self.nodes:
                raise ValueError(
                    f"Link {lnk.id} references unknown node(s): {lnk.from_node} -> {lnk.to_node}"
                )
            self.adj[lnk.from_node].append(lnk)
            self.graph.add_edge(
                lnk.from_node,
                lnk.to_node,
                link_id=lnk.id,
                length_km=lnk.length_km,
                free_flow_time_min=lnk.free_flow_time_min,
                capacity=lnk.capacity,
                bpr_b=lnk.bpr_b,
                bpr_power=lnk.bpr_power,
            )

    @property
    def is_geographic(self) -> bool:
        """True only for WGS84 lat/lon networks safe to render on a real street map."""
        return self.coordinate_system == "wgs84"

    @property
    def total_demand(self) -> float:
        return sum(self.od_demand.values())

    @property
    def node_count(self) -> int:
        return len(self.nodes)

    @property
    def link_count(self) -> int:
        return len(self.links)

    def is_strongly_connected(self) -> bool:
        if not self.nodes:
            return False
        return nx.is_strongly_connected(self.graph)

    def summary(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "coordinate_system": self.coordinate_system,
            "is_geographic": self.is_geographic,
            "node_count": self.node_count,
            "link_count": self.link_count,
            "strongly_connected": self.is_strongly_connected(),
            "od_pair_count": len(self.od_demand),
            "total_demand": self.total_demand,
            "hub_count": len(self.hubs),
            "metadata": self.metadata,
        }
