"""Pydantic v2 request and response schemas for Meridian API v1."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field

VehicleMode = Literal["car", "motorcycle", "truck", "walk"]
RoutePriority = Literal["fastest", "shortest", "low_congestion", "eco", "balanced"]
NetworkId = Literal["sioux_falls", "hyderabad"]
SolverName = Literal["DIJKSTRA", "ASTAR", "CGA", "QIGA", "QUBO"]
WeatherPreset = Literal["clear", "rain", "heavy_rain", "fog"]
DataSourceTag = Literal["LIVE", "ESTIMATED", "MODELLED", "UNAVAILABLE"]

WEATHER_PRESET_FACTORS: dict[str, float] = {
    "clear": 1.0,
    "rain": 0.80,
    "heavy_rain": 0.65,
    "fog": 0.75,
}


class LatLng(BaseModel):
    lat: float = Field(..., ge=-90.0, le=90.0)
    lng: float = Field(..., ge=-180.0, le=180.0)


class RouteRequest(BaseModel):
    origin: LatLng
    destination: LatLng
    mode: VehicleMode = Field(
        default="car",
        description="Routing profile: car, motorcycle, truck, or walk (pedestrian).",
    )
    priority: RoutePriority = "fastest"
    origin_label: str | None = Field(default=None, max_length=160)
    destination_label: str | None = Field(default=None, max_length=160)
    max_alternatives: int = Field(default=2, ge=0, le=3)
    prefer_local_graph: bool = Field(
        default=False,
        description="If true, route directly on the prebuilt Hyderabad OSMnx graph.",
    )


class ManeuverStep(BaseModel):
    instruction: str
    distance_km: float
    duration_min: float
    street_name: str | None = None


class RouteSegmentCongestion(BaseModel):
    link_id: str | None = None
    road_name: str | None = None
    coordinates: list[list[float]]
    vc_ratio: float
    state: Literal["free", "moderate", "heavy", "severe"]
    color: str
    has_incident: bool = False
    source: DataSourceTag = "MODELLED"


class RouteOption(BaseModel):
    id: str
    label: str
    is_selected_default: bool = False
    recommended: bool = False
    rank: int = 1
    optimization_score: float = 0.0
    selection_reason: str | None = None
    incident_exposure_count: int = 0
    provider: str
    data_source_label: str
    costing_used: str
    costing_note: str | None = None
    traffic_mode: Literal["live_tomtom", "simulated_bpr"] = "simulated_bpr"
    live_traffic_applied: bool = False
    traffic_delay_source: str | None = None
    data_sources: dict[str, DataSourceTag] = Field(default_factory=dict)
    distance_km: float
    base_duration_min: float
    duration_min: float
    delay_min: float
    co2_kg: float
    mean_vc: float
    max_vc: float
    overlap_with_primary_pct: float = 100.0
    geometry: list[list[float]]
    segments: list[RouteSegmentCongestion]
    steps: list[ManeuverStep]
    warnings: list[str] = Field(default_factory=list)


class RouteResponse(BaseModel):
    traffic_mode: Literal["live_tomtom", "simulated_bpr"] = "simulated_bpr"
    live_traffic_applied: bool = False
    provider_status: str | None = None
    priority: RoutePriority = "fastest"
    provider_chain_attempted: list[str]
    primary_provider: str
    mode: VehicleMode
    simulation_hour: float
    weather_factor: float
    active_incident_count: int
    live_incident_count: int = 0
    attribution: str = "© OpenStreetMap contributors"
    routes: list[RouteOption]
    request_id: int | None = None


class SimulateUpdateRequest(BaseModel):
    hour: float | None = Field(default=None, ge=0.0, le=24.0)
    weather_factor: float | None = Field(default=None, ge=0.4, le=1.0)
    weather_preset: WeatherPreset | None = None
    demand_multiplier: float | None = Field(default=None, ge=0.2, le=2.5)


class IncidentCreateRequest(BaseModel):
    network_id: NetworkId = "hyderabad"
    link_id: str = Field(..., min_length=1, max_length=120)
    label: str = Field(..., min_length=2, max_length=160)
    incident_type: Literal["lane_closure", "disabled_vehicle", "signal_fault", "roadwork"] = (
        "lane_closure"
    )
    capacity_multiplier: float = Field(
        default=0.30,
        ge=0.0,
        le=1.0,
        description="Fraction of link capacity remaining (0.0 = closed, 0.30 = 30% capacity).",
    )


class BenchmarkRequest(BaseModel):
    network_id: NetworkId = "sioux_falls"
    solvers: list[SolverName] = Field(
        default_factory=lambda: ["DIJKSTRA", "ASTAR", "CGA", "QIGA", "QUBO"],
        min_length=1,
    )
    fleet_size: int = Field(default=30, ge=2, le=120)
    demand_scale: float = Field(
        default=1.0,
        ge=0.1,
        le=5.0,
        description="Multiplier applied to scenario base per-vehicle demand.",
    )
    k_paths: int = Field(default=4, ge=1, le=8)
    seed: int = Field(default=42, ge=0, le=2_147_483_647)
    repeats: int = Field(default=1, ge=1, le=10)
    pop_size: int = Field(default=20, ge=4, le=80)
    max_generations: int = Field(default=30, ge=1, le=150)
    qubo_steps: int = Field(default=400, ge=20, le=3000)
    qubo_reads: int = Field(default=2, ge=1, le=8)
    overload_weight: float = Field(default=5.0, ge=0.0, le=50.0)


class GeocodeResult(BaseModel):
    id: str
    name: str
    short_name: str
    lat: float
    lng: float
    source: str
    place_type: str = "place"


class GeocodeResponse(BaseModel):
    query: str
    cached: bool
    results: list[GeocodeResult]
    attribution: str = "© OpenStreetMap contributors"
    note: str | None = None


class ApiEnvelopeNote(BaseModel):
    formula_refs: dict[str, str]
    data: dict[str, Any]
