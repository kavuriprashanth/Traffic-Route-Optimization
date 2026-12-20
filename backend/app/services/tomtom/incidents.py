"""TomTom Traffic Incidents API v5 service (live accidents, closures, jams, roadworks)."""

from __future__ import annotations

import math
from typing import Any

from app.services.tomtom.cache import TTLCache
from app.services.tomtom.client import TomTomClient, TomTomError

# Hyderabad bounding box (west, south, east, north) matching hyderabad_graph.json.gz.
HYDERABAD_BBOX_STR = "78.30,17.30,78.55,17.55"

ICON_CATEGORIES: dict[int, str] = {
    0: "Unknown",
    1: "Accident",
    2: "Fog",
    3: "Dangerous conditions",
    4: "Rain",
    5: "Ice",
    6: "Traffic jam",
    7: "Lane closed",
    8: "Road closed",
    9: "Roadworks",
    10: "Wind",
    11: "Flooding",
    14: "Broken-down vehicle",
}

MAGNITUDE_LABELS: dict[int, str] = {
    0: "unknown",
    1: "minor",
    2: "moderate",
    3: "major",
    4: "closure",
}


def _extract_coords(
    geometry: dict[str, Any],
) -> tuple[float | None, float | None, list[list[float]]]:
    gtype = geometry.get("type")
    raw = geometry.get("coordinates")
    if not raw:
        return None, None, []

    if gtype == "Point" and len(raw) >= 2:
        lng, lat = float(raw[0]), float(raw[1])
        return round(lat, 5), round(lng, 5), [[round(lat, 5), round(lng, 5)]]

    if gtype == "LineString" and isinstance(raw, list):
        step = max(1, math.ceil(len(raw) / 24))
        pts = [[round(float(p[1]), 5), round(float(p[0]), 5)] for p in raw[::step] if len(p) >= 2]
        if raw and len(raw[-1]) >= 2:
            last = [round(float(raw[-1][1]), 5), round(float(raw[-1][0]), 5)]
            if not pts or pts[-1] != last:
                pts.append(last)
        if pts:
            mid = pts[len(pts) // 2]
            return mid[0], mid[1], pts

    if gtype == "MultiLineString" and isinstance(raw, list) and raw:
        first_line = raw[0]
        if isinstance(first_line, list) and first_line and len(first_line[0]) >= 2:
            pts = [
                [round(float(p[1]), 5), round(float(p[0]), 5)]
                for p in first_line[:24]
                if len(p) >= 2
            ]
            mid = pts[len(pts) // 2]
            return mid[0], mid[1], pts

    return None, None, []


class TomTomIncidentsService:
    def __init__(self, client: TomTomClient, ttl_seconds: int = 60) -> None:
        self.client = client
        self.cache: TTLCache[dict[str, Any]] = TTLCache(ttl_seconds=ttl_seconds)

    def fetch_incidents(
        self,
        *,
        force_refresh: bool = False,
        max_items: int = 120,
    ) -> dict[str, Any]:
        cache_key = "hyderabad_incidents_v5"
        if not force_refresh:
            fresh = self.cache.get_fresh(cache_key)
            if fresh is not None:
                return {
                    **fresh.value,
                    "cached": True,
                    "stale": False,
                    "updated_at": fresh.fetched_at_utc,
                }

        if not self.client.is_configured:
            return {
                "status": "not_configured",
                "message": "TOMTOM_API_KEY is not configured on the backend.",
                "incidents": [],
                "total_provider_count": 0,
                "cached": False,
                "stale": False,
                "updated_at": None,
                "source": "UNAVAILABLE",
            }

        fields = (
            "{incidents{type,geometry{type,coordinates},"
            "properties{id,iconCategory,magnitudeOfDelay,events{description,code},"
            "startTime,endTime,from,to,length,delay,roadNumbers}}}"
        )
        try:
            data = self.client.get_json(
                "traffic/services/5/incidentDetails",
                {
                    "bbox": HYDERABAD_BBOX_STR,
                    "fields": fields,
                    "language": "en-GB",
                    "categoryFilter": "0,1,2,3,4,5,6,7,8,9,10,11,14",
                    "timeValidityFilter": "present",
                },
            )
            raw_incidents = data.get("incidents") or []
            parsed: list[dict[str, Any]] = []
            for item in raw_incidents:
                props = item.get("properties") or {}
                geom = item.get("geometry") or {}
                lat, lng, coords = _extract_coords(geom)
                if lat is None or lng is None:
                    continue

                cat_code = int(props.get("iconCategory", 0) or 0)
                mag_code = int(props.get("magnitudeOfDelay", 0) or 0)
                events = props.get("events") or []
                desc = (
                    str(events[0].get("description"))
                    if events and events[0].get("description")
                    else ICON_CATEGORIES.get(cat_code, "Traffic incident")
                )
                road_from = props.get("from")
                road_to = props.get("to")
                road_label = (
                    f"{road_from} → {road_to}"
                    if road_from and road_to and road_from != road_to
                    else (road_from or road_to or "Hyderabad corridor")
                )
                delay_s = float(props.get("delay") or 0.0)
                is_closure = cat_code in (7, 8) or mag_code == 4

                parsed.append(
                    {
                        "id": str(props.get("id") or f"tt-{len(parsed)}"),
                        "source": "LIVE",
                        "provider": "tomtom",
                        "category_code": cat_code,
                        "category": ICON_CATEGORIES.get(cat_code, "Traffic incident"),
                        "label": desc,
                        "road_name": road_label,
                        "road_numbers": props.get("roadNumbers") or [],
                        "severity": MAGNITUDE_LABELS.get(mag_code, "unknown"),
                        "magnitude": mag_code,
                        "is_closure": is_closure,
                        "delay_s": round(delay_s, 1),
                        "length_m": round(float(props.get("length") or 0.0), 1),
                        "start_time": props.get("startTime"),
                        "end_time": props.get("endTime"),
                        "lat": lat,
                        "lng": lng,
                        "coordinates": coords,
                    }
                )

            # Prioritize closures, accidents, major severity, and longest delays.
            parsed.sort(
                key=lambda x: (
                    not x["is_closure"],
                    x["category_code"] != 1,
                    -x["magnitude"],
                    -x["delay_s"],
                )
            )
            result = {
                "status": "live",
                "message": None,
                "incidents": parsed[:max_items],
                "total_provider_count": len(parsed),
                "source": "LIVE",
            }
            entry = self.cache.set(cache_key, result)
            return {**result, "cached": False, "stale": False, "updated_at": entry.fetched_at_utc}

        except TomTomError as exc:
            stale_entry, _ = self.cache.get_any(cache_key)
            if stale_entry is not None:
                return {
                    **stale_entry.value,
                    "status": "stale",
                    "message": f"{exc} Showing cached incidents from {stale_entry.fetched_at_utc}.",
                    "cached": True,
                    "stale": True,
                    "updated_at": stale_entry.fetched_at_utc,
                }
            return {
                "status": exc.status_code,
                "message": str(exc),
                "incidents": [],
                "total_provider_count": 0,
                "cached": False,
                "stale": False,
                "updated_at": None,
                "source": "UNAVAILABLE",
            }
