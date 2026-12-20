"""Backend geocoding proxy respecting Nominatim's usage policy.

- Matches Hyderabad's 16 preloaded corridor hubs locally first.
- Sends a proper User-Agent header to Nominatim.
- Enforces at most 1 outbound Nominatim request per second (thread-safe).
- Caches responses by normalized query so repeated lookups never hit Nominatim.
"""

from __future__ import annotations

import threading
import time
from typing import Any

import httpx

from app.config import Settings
from app.schemas import GeocodeResponse, GeocodeResult
from graph.loader import load_network


class GeocodingError(RuntimeError):
    """Raised when an upstream geocoding provider fails."""


class GeocodingProxy:
    def __init__(
        self,
        settings: Settings,
        *,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        self.settings = settings
        self.transport = transport
        self._lock = threading.Lock()
        self._last_request_ts = 0.0
        self._cache: dict[tuple[str, int], list[GeocodeResult]] = {}

    def _search_local_hubs(self, query: str, limit: int) -> list[GeocodeResult]:
        q_low = query.strip().lower()
        hyd = load_network("hyderabad")
        matches: list[GeocodeResult] = []
        for hub in hyd.hubs:
            hay = f"{hub.name} {hub.short_name} {hub.id} {hub.hub_type}".lower()
            if q_low in hay:
                matches.append(
                    GeocodeResult(
                        id=f"hub:{hub.id}",
                        name=hub.name,
                        short_name=hub.short_name,
                        lat=hub.lat,
                        lng=hub.lng,
                        source="hyderabad_hubs_local",
                        place_type=hub.hub_type,
                    )
                )
        return matches[:limit]

    def _respect_rate_limit(self) -> None:
        min_gap = self.settings.nominatim_min_interval_s
        while True:
            with self._lock:
                elapsed = time.monotonic() - self._last_request_ts
                if elapsed >= min_gap:
                    self._last_request_ts = time.monotonic()
                    return
                wait_s = min_gap - elapsed
            time.sleep(wait_s)

    def search(self, query: str, *, limit: int = 6) -> GeocodeResponse:
        cleaned = query.strip()
        if len(cleaned) < 2:
            return GeocodeResponse(
                query=cleaned,
                cached=True,
                results=[],
                note="Enter at least 2 characters to search.",
            )

        cache_key = (cleaned.lower(), limit)
        with self._lock:
            if cache_key in self._cache:
                return GeocodeResponse(
                    query=cleaned,
                    cached=True,
                    results=list(self._cache[cache_key]),
                )

        local_hits = self._search_local_hubs(cleaned, limit)
        if len(local_hits) >= limit:
            with self._lock:
                self._cache[cache_key] = list(local_hits)
            return GeocodeResponse(query=cleaned, cached=False, results=local_hits)

        # Query Nominatim for additional real-world matches.
        self._respect_rate_limit()
        url = f"{self.settings.nominatim_url}/search"
        params = {
            "q": cleaned,
            "format": "jsonv2",
            "limit": str(limit),
            "addressdetails": "0",
            "countrycodes": "in",
        }
        headers = {
            "User-Agent": self.settings.nominatim_user_agent,
            "Accept": "application/json",
        }
        try:
            with httpx.Client(
                timeout=self.settings.geocoding_timeout_s,
                transport=self.transport,
            ) as client:
                resp = client.get(url, params=params, headers=headers)
                resp.raise_for_status()
                items: list[dict[str, Any]] = resp.json()
        except httpx.HTTPError as exc:
            if local_hits:
                with self._lock:
                    self._cache[cache_key] = list(local_hits)
                return GeocodeResponse(
                    query=cleaned,
                    cached=False,
                    results=local_hits,
                    note=f"Nominatim unavailable ({exc.__class__.__name__}); showing local hubs.",
                )
            raise GeocodingError(f"Nominatim geocoding failed: {exc}") from exc

        combined = list(local_hits)
        seen_coords = {(round(r.lat, 4), round(r.lng, 4)) for r in combined}
        for item in items:
            try:
                lat = float(item["lat"])
                lng = float(item["lon"])
            except (KeyError, TypeError, ValueError):
                continue
            coord_key = (round(lat, 4), round(lng, 4))
            if coord_key in seen_coords:
                continue
            seen_coords.add(coord_key)
            display_name = str(item.get("display_name", cleaned))
            short_name = display_name.split(",")[0].strip() or display_name
            combined.append(
                GeocodeResult(
                    id=f"nom:{item.get('place_id', len(combined))}",
                    name=display_name,
                    short_name=short_name,
                    lat=lat,
                    lng=lng,
                    source="nominatim",
                    place_type=str(item.get("type", "place")),
                )
            )
            if len(combined) >= limit:
                break

        with self._lock:
            self._cache[cache_key] = list(combined)
        return GeocodeResponse(query=cleaned, cached=False, results=combined)
