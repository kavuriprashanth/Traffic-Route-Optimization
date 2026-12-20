"""CLI benchmark runner printing real Phase 2 results and QUBO sizes."""

from __future__ import annotations

from graph.loader import load_network
from solvers import (
    compare_solvers,
    make_hyderabad_hub_scenario,
    make_sioux_falls_fleet_scenario,
    run_frank_wolfe,
)


def main() -> None:
    sf = load_network("sioux_falls")
    fw_so = run_frank_wolfe(sf, sf.od_demand, mode="system_optimum", max_iterations=200)
    fw_ue = run_frank_wolfe(sf, sf.od_demand, mode="user_equilibrium", max_iterations=200)
    print("=== FULL SIOUX FALLS TNTP (360,600 demand) ===")
    print(
        f"FW-SO: tstt={fw_so.tstt:,.2f}, lb={fw_so.lower_bound_tstt:,.2f}, "
        f"rel_gap={fw_so.relative_gap:.5f}, iters={fw_so.iterations}, "
        f"ms={fw_so.runtime_ms}, max_vc={fw_so.max_vc:.2f}"
    )
    print(
        f"FW-UE: tstt={fw_ue.tstt:,.2f}, rel_gap={fw_ue.relative_gap:.5f}, "
        f"iters={fw_ue.iterations}, ms={fw_ue.runtime_ms}, max_vc={fw_ue.max_vc:.2f}"
    )

    for label, nveh, dem in [
        ("SF Light", 30, 1000.0),
        ("SF Moderate", 40, 2500.0),
        ("SF Heavy", 40, 4000.0),
    ]:
        trips = make_sioux_falls_fleet_scenario(
            sf, num_vehicles=nveh, demand_per_vehicle=dem, seed=42
        )
        print(f"\n=== {label} ({nveh} veh x {dem:.0f} = {sum(t.demand for t in trips):,.0f}) ===")
        out = compare_solvers(
            sf,
            trips,
            k=4,
            seed=42,
            pop_size=24,
            max_generations=40,
            qubo_steps=600,
            qubo_reads=3,
            print_qubo_size=True,
        )
        rb = out["reference_bound"]
        print(
            f"Bound LB={rb['so_lower_bound_tstt']:,.1f} | "
            f"FW-SO={rb['so_tstt']:,.1f} ({rb['so_gap_pct']:.2f}%) | "
            f"FW-UE={rb['ue_tstt']:,.1f} ({rb['ue_gap_pct']:.2f}%)"
        )
        for name, res in out["results"].items():
            print(
                f"  {name:8s} tstt={res.metrics.tstt:12,.1f} "
                f"gap={res.gap_to_bound_pct:6.2f}% "
                f"obj={res.metrics.objective:13,.1f} "
                f"max_vc={res.metrics.max_vc:.2f} "
                f"bn={res.metrics.severe_bottlenecks} "
                f"ms={res.runtime_ms:7.2f}"
            )

    hyd = load_network("hyderabad")
    htrips = make_hyderabad_hub_scenario(hyd, num_vehicles=16, demand_per_vehicle=800.0)
    print(f"\n=== Hyderabad Hubs (16 veh x 800 = {sum(t.demand for t in htrips):,.0f}) ===")
    hout = compare_solvers(
        hyd,
        htrips,
        k=3,
        seed=42,
        pop_size=16,
        max_generations=20,
        qubo_steps=300,
        qubo_reads=2,
        print_qubo_size=True,
    )
    rb = hout["reference_bound"]
    print(
        f"Bound LB={rb['so_lower_bound_tstt']:,.1f} | "
        f"FW-SO={rb['so_tstt']:,.1f} ({rb['so_gap_pct']:.2f}%) | "
        f"FW-UE={rb['ue_tstt']:,.1f} ({rb['ue_gap_pct']:.2f}%)"
    )
    d_exp = hout["results"]["DIJKSTRA"].metadata["expanded_nodes_unique_od"]
    a_exp = hout["results"]["ASTAR"].metadata["expanded_nodes_unique_od"]
    print(f"Expanded nodes (unique OD): Dijkstra={d_exp} vs A*={a_exp}")
    for name, res in hout["results"].items():
        print(
            f"  {name:8s} tstt={res.metrics.tstt:12,.1f} "
            f"gap={res.gap_to_bound_pct:6.2f}% "
            f"obj={res.metrics.objective:13,.1f} "
            f"max_vc={res.metrics.max_vc:.2f} "
            f"bn={res.metrics.severe_bottlenecks} "
            f"ms={res.runtime_ms:7.2f}"
        )


if __name__ == "__main__":
    main()
