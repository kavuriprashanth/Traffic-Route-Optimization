"""Thread-safe TTL cache with stale-while-error support for provider traffic data."""

from __future__ import annotations

import threading
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Generic, TypeVar

T = TypeVar("T")


@dataclass(slots=True)
class CacheEntry(Generic[T]):
    value: T
    fetched_at_utc: str
    fetched_monotonic: float
    expires_monotonic: float


class TTLCache(Generic[T]):
    """In-memory TTL cache that preserves stale values for graceful outage handling."""

    def __init__(self, ttl_seconds: float) -> None:
        self.ttl_seconds = max(1.0, float(ttl_seconds))
        self._lock = threading.Lock()
        self._entries: dict[str, CacheEntry[T]] = {}

    def get_fresh(self, key: str) -> CacheEntry[T] | None:
        now = time.monotonic()
        with self._lock:
            entry = self._entries.get(key)
            if entry is not None and now < entry.expires_monotonic:
                return entry
        return None

    def get_any(self, key: str) -> tuple[CacheEntry[T] | None, bool]:
        """Return ``(entry, is_stale)`` if cached at all, else ``(None, False)``."""
        now = time.monotonic()
        with self._lock:
            entry = self._entries.get(key)
            if entry is None:
                return None, False
            return entry, now >= entry.expires_monotonic

    def set(self, key: str, value: T, ttl_seconds: float | None = None) -> CacheEntry[T]:
        now = time.monotonic()
        ttl = self.ttl_seconds if ttl_seconds is None else max(1.0, float(ttl_seconds))
        entry = CacheEntry(
            value=value,
            fetched_at_utc=datetime.now(timezone.utc).isoformat(),
            fetched_monotonic=now,
            expires_monotonic=now + ttl,
        )
        with self._lock:
            self._entries[key] = entry
        return entry

    def clear(self) -> None:
        with self._lock:
            self._entries.clear()
