"""Environment-backed runtime settings for Meridian API.

API keys live strictly on the server and are never returned to clients.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

DEFAULT_DB_PATH = Path(__file__).resolve().parent.parent / "data" / "meridian_runs.db"


@dataclass(slots=True)
class Settings:
    app_version: str
    allowed_origins: list[str]
    valhalla_url: str
    stadia_api_key: str
    osrm_url: str
    nominatim_url: str
    nominatim_user_agent: str
    db_path: Path
    routing_timeout_s: float = 10.0
    geocoding_timeout_s: float = 8.0
    nominatim_min_interval_s: float = 1.05


def load_settings() -> Settings:
    raw_origins = os.getenv("ALLOWED_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173")
    origins = [o.strip() for o in raw_origins.split(",") if o.strip()]
    db_env = os.getenv("MERIDIAN_DB_PATH", "").strip()
    return Settings(
        app_version="0.3.0",
        allowed_origins=origins or ["http://localhost:5173"],
        valhalla_url=os.getenv("VALHALLA_URL", "").strip().rstrip("/"),
        stadia_api_key=os.getenv("STADIA_API_KEY", "").strip(),
        osrm_url=os.getenv("OSRM_URL", "https://router.project-osrm.org").strip().rstrip("/"),
        nominatim_url=os.getenv(
            "NOMINATIM_URL", "https://nominatim.openstreetmap.org"
        ).strip().rstrip("/"),
        nominatim_user_agent=os.getenv(
            "NOMINATIM_USER_AGENT",
            "MeridianRouteLab/0.3 (academic route decision-support project)",
        ).strip(),
        db_path=Path(db_env) if db_env else DEFAULT_DB_PATH,
    )
