"""Resilient HTTP client for TomTom APIs (never leaks TOMTOM_API_KEY)."""

from __future__ import annotations

import time
from typing import Any

import httpx

from app.config import Settings


class TomTomError(RuntimeError):
    """Base exception for TomTom upstream issues."""

    status_code: str = "unavailable"


class TomTomNotConfiguredError(TomTomError):
    status_code = "not_configured"


class TomTomAuthError(TomTomError):
    status_code = "auth_error"


class TomTomRateLimitError(TomTomError):
    status_code = "rate_limited"


class TomTomUnavailableError(TomTomError):
    status_code = "unavailable"


class TomTomClient:
    """Shared server-side TomTom REST wrapper with timeouts and bounded retries."""

    def __init__(
        self,
        settings: Settings,
        *,
        transport: httpx.BaseTransport | None = None,
        max_retries: int = 2,
    ) -> None:
        self.settings = settings
        self.transport = transport
        self.max_retries = max_retries

    @property
    def is_configured(self) -> bool:
        return bool(self.settings.tomtom_api_key)

    def _redact(self, text: str) -> str:
        key = self.settings.tomtom_api_key
        if key and key in text:
            return text.replace(key, "[REDACTED]")
        return text

    def get_json(self, path: str, params: dict[str, Any]) -> dict[str, Any]:
        """Issue a GET request with retry/backoff, never including API key in errors."""
        if not self.is_configured:
            raise TomTomNotConfiguredError("TOMTOM_API_KEY is not configured on the server.")

        url = f"{self.settings.tomtom_base_url}/{path.lstrip('/')}"
        query = dict(params)
        query["key"] = self.settings.tomtom_api_key

        last_exc: Exception | None = None
        for attempt in range(self.max_retries + 1):
            try:
                with httpx.Client(
                    timeout=self.settings.tomtom_timeout_s,
                    transport=self.transport,
                ) as client:
                    resp = client.get(url, params=query)

                if resp.status_code in (401, 403):
                    raise TomTomAuthError(
                        "TomTom rejected the configured API key (HTTP "
                        f"{resp.status_code}). Check TOMTOM_API_KEY permissions."
                    )
                if resp.status_code == 429:
                    if attempt < self.max_retries:
                        time.sleep(0.4 * (attempt + 1))
                        continue
                    raise TomTomRateLimitError(
                        "TomTom rate limit or daily quota reached (HTTP 429)."
                    )
                if resp.status_code >= 500:
                    if attempt < self.max_retries:
                        time.sleep(0.35 * (attempt + 1))
                        continue
                    raise TomTomUnavailableError(
                        f"TomTom service error (HTTP {resp.status_code})."
                    )
                if resp.status_code >= 400:
                    snippet = self._redact(resp.text[:180])
                    raise TomTomUnavailableError(
                        f"TomTom request failed (HTTP {resp.status_code}): {snippet}"
                    )

                data = resp.json()
                if not isinstance(data, dict):
                    raise TomTomUnavailableError("TomTom returned an unexpected JSON shape.")
                return data
            except (TomTomAuthError, TomTomRateLimitError, TomTomNotConfiguredError):
                raise
            except (httpx.TimeoutException, httpx.NetworkError) as exc:
                last_exc = exc
                if attempt < self.max_retries:
                    time.sleep(0.3 * (attempt + 1))
                    continue
                raise TomTomUnavailableError(
                    f"TomTom network/timeout error: {self._redact(exc.__class__.__name__)}"
                ) from None
            except ValueError as exc:
                raise TomTomUnavailableError(
                    f"Invalid TomTom JSON response: {self._redact(str(exc))}"
                ) from None

        msg = self._redact(str(last_exc)) if last_exc else "unknown error"
        raise TomTomUnavailableError(f"TomTom unavailable: {msg}")
