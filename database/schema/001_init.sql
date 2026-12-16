-- Spatial Schema for Planned PostgreSQL / PostGIS Persistence
-- Note: Runtime FastAPI optimization currently operates on in-memory graphs;
-- this schema prepares relational + WGS84 (SRID 4326) spatial storage.

CREATE EXTENSION IF NOT EXISTS postgis;

CREATE TABLE IF NOT EXISTS road_nodes (
    node_id VARCHAR(64) PRIMARY KEY,
    name VARCHAR(255),
    geom GEOMETRY(POINT, 4326) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS road_segments (
    segment_id VARCHAR(64) PRIMARY KEY,
    source_node VARCHAR(64) NOT NULL REFERENCES road_nodes(node_id),
    target_node VARCHAR(64) NOT NULL REFERENCES road_nodes(node_id),
    road_name VARCHAR(255),
    road_type VARCHAR(64),
    free_flow_time_mins DOUBLE PRECISION NOT NULL CHECK (free_flow_time_mins >= 0),
    capacity_veh_hr DOUBLE PRECISION NOT NULL CHECK (capacity_veh_hr > 0),
    distance_km DOUBLE PRECISION NOT NULL CHECK (distance_km >= 0),
    geom GEOMETRY(LINESTRING, 4326) NOT NULL
);

CREATE TABLE IF NOT EXISTS traffic_observations (
    observation_id BIGSERIAL PRIMARY KEY,
    segment_id VARCHAR(64) NOT NULL REFERENCES road_segments(segment_id),
    observed_volume_veh_hr DOUBLE PRECISION NOT NULL CHECK (observed_volume_veh_hr >= 0),
    travel_time_mins DOUBLE PRECISION NOT NULL CHECK (travel_time_mins >= 0),
    weather_factor DOUBLE PRECISION NOT NULL DEFAULT 1.0,
    is_simulated BOOLEAN NOT NULL DEFAULT TRUE,
    recorded_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS incident_logs (
    incident_id BIGSERIAL PRIMARY KEY,
    segment_id VARCHAR(64) NOT NULL REFERENCES road_segments(segment_id),
    capacity_multiplier DOUBLE PRECISION NOT NULL CHECK (capacity_multiplier > 0 AND capacity_multiplier <= 1.0),
    reason VARCHAR(255),
    active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_road_nodes_geom ON road_nodes USING GIST (geom);
CREATE INDEX IF NOT EXISTS idx_road_segments_geom ON road_segments USING GIST (geom);
CREATE INDEX IF NOT EXISTS idx_traffic_observations_segment_time ON traffic_observations (segment_id, recorded_at DESC);
