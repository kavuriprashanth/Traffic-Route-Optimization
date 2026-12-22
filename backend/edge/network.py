"""Build the two-route tabletop graph using Meridian's shared graph model."""

from __future__ import annotations

from edge.config import EdgeConfig, RouteConfig
from graph.models import LinkData, NodeData, RoadNetwork

ORIGIN = "origin"
DESTINATION = "destination"


def build_network(config: EdgeConfig) -> RoadNetwork:
    nodes = {
        ORIGIN: NodeData(ORIGIN, 0.0, 0.0, label="Origin", is_zone=True),
        DESTINATION: NodeData(DESTINATION, 10.0, 0.0, label="Destination", is_zone=True),
        "route_A_node": NodeData("route_A_node", 4.0, 1.0, label="Route A"),
        "route_B_node": NodeData("route_B_node", 6.0, -1.0, label="Route B"),
    }
    links: list[LinkData] = []
    for route in config.routes:
        route_node = f"route_{route.route_id}_node"
        links.extend(
            [
                LinkData(
                    id=f"connector_{route.route_id}",
                    from_node=ORIGIN,
                    to_node=route_node,
                    length_km=0.0,
                    free_flow_time_min=0.0,
                    capacity=config.connector_capacity,
                    bpr_b=0.0,
                    bpr_power=1.0,
                    metadata={"connector": True},
                ),
                _route_link(route_node, route),
            ]
        )
    return RoadNetwork(
        network_id="tabletop_two_route",
        name="Tabletop Two-Route Network",
        coordinate_system="schematic",
        nodes=nodes,
        links=links,
        od_demand={(ORIGIN, DESTINATION): 0.0},
        metadata={"data_source": "configurable prototype network"},
    )


def route_link_id(route_id: str) -> str:
    return f"route_{route_id}"


def _route_link(route_node: str, route: RouteConfig) -> LinkData:
    return LinkData(
        id=route_link_id(route.route_id),
        from_node=route_node,
        to_node=DESTINATION,
        length_km=route.length_km,
        free_flow_time_min=route.free_flow_time_min,
        capacity=route.capacity_vehicles_per_hour,
        bpr_b=route.bpr_b,
        bpr_power=route.bpr_power,
        name=f"Route {route.route_id}",
        metadata={"route_id": route.route_id},
    )
