"""Minimal Phase 0 FastAPI entrypoint for Meridian.

Full /api/v1 routing, simulation, incident, benchmark, and geocoding
endpoints are added in Phase 3.
"""

import os

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

APP_VERSION = "0.1.0"

app = FastAPI(
    title="Meridian API",
    version=APP_VERSION,
    description=(
        "Route decision-support and reproducible traffic optimization engine. "
        "Traffic state is simulated via BPR unless a real feed is connected. "
        "QIGA and QUBO run classically on CPU."
    ),
)

raw_origins = os.getenv("ALLOWED_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173")
allowed_origins = [origin.strip() for origin in raw_origins.split(",") if origin.strip()]

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=False,
    allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
    allow_headers=["*"],
)


def _health_payload() -> dict:
    return {
        "status": "healthy",
        "service": "meridian-api",
        "version": APP_VERSION,
        "traffic_mode": "simulated_bpr",
        "execution_mode": "classical_cpu",
    }


@app.get("/health", tags=["system"])
def health_root() -> dict:
    """Top-level health alias."""
    return _health_payload()


@app.get("/api/v1/health", tags=["system"])
def health_v1() -> dict:
    """Versioned health check consumed by the frontend and container probes."""
    return _health_payload()
