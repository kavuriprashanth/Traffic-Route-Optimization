# Sioux Falls TNTP Dataset

Verbatim files downloaded from the public [TransportationNetworks](https://github.com/bstabler/TransportationNetworks) repository (`master/SiouxFalls/`):

- `SiouxFalls_net.tntp` — 24 nodes, 76 directed links, 24 zones (`capacity`, `length`, `free_flow_time`, per-link BPR `b` and `power`, `speed`, `toll`, `link_type`).
- `SiouxFalls_trips.tntp` — 24×24 Origin–Destination trip table (`<TOTAL OD FLOW> 360600.0`).
- `SiouxFalls_node.tntp` — 24 node `(X, Y)` coordinates used **strictly as a schematic layout** (`coordinate_system = "schematic"`).

## Notes

- **Schematic layout only:** Per Meridian data-model policy, Sioux Falls is tagged `coordinate_system = "schematic"` so the UI never plots it on a geographic Leaflet street map.
- **Per-link BPR parameters:** `b` (`alpha`) and `power` (`beta`) are parsed per link directly from `SiouxFalls_net.tntp` and passed directly to the BPR latency function.
- **Legacy comparison:** The pre-rebuild hardcoded network in `main` had 68 links with synthetic capacities `35–60`, 2 invented links, 6 missing links, and no node coordinates.
