"""Retrieve representative vehicle images from CarImages (carimagesapi.com).

CarImages returns studio renders of a make/model/generation, never photographs
of the specific listing being assessed. This service resolves the render URL
and source metadata; it does not download or redistribute image bytes.

The ``/image`` endpoint does not return JSON: it answers with a ``302``
redirect to a signed, expiring CDN URL. When the vehicle cannot be served
(unknown model, quota, rate limit) it answers ``200`` with a generic
placeholder image instead, which this service reports as unavailable.
"""

from __future__ import annotations

import copy
import hashlib
import json
import logging
import os
import re
import time
from collections.abc import Callable, Mapping
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urljoin, urlparse

import requests


LOGGER = logging.getLogger(__name__)
API_URL = "https://carimagesapi.com/image"
SOURCE_URL = "https://carimagesapi.com"
PROVIDER = "CarImages"
# The CDN URL is signed and expires, so keep the cache short. The effective
# expiry is also capped by the URL's own ``expires`` timestamp.
DEFAULT_CACHE_TTL_SECONDS = 60 * 60
_EXPIRY_MARGIN_SECONDS = 60
_REDIRECT_STATUSES = {301, 302, 303, 307, 308}
_RESPONSE_HEADERS = {
    "X-CI-View": "view",
    "X-CI-Color": "color",
    "X-CI-Library": "library",
}
_QUERY_KEY_PATTERN = re.compile(r"(?i)([?&](?:api_)?key=|[?&]sig=)[^&\s\"']+")


class _QueryKeyRedactingFilter(logging.Filter):
    """Redact the CarImages query credential from HTTP-client debug logs."""

    def filter(self, record: logging.LogRecord) -> bool:
        try:
            message = record.getMessage()
        except Exception:
            return True
        redacted = _QUERY_KEY_PATTERN.sub(r"\1[REDACTED]", message)
        if redacted != message:
            record.msg = redacted
            record.args = ()
        return True


def _valid_http_url(value: Any) -> str | None:
    if not isinstance(value, str):
        return None
    candidate = value.strip()
    parsed = urlparse(candidate)
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        return None
    return candidate


def _env_ttl() -> int:
    raw = os.getenv("CARIMAGES_CACHE_TTL_SECONDS")
    if raw is None:
        return DEFAULT_CACHE_TTL_SECONDS
    try:
        value = int(raw)
    except (TypeError, ValueError):
        LOGGER.warning("Invalid CARIMAGES_CACHE_TTL_SECONDS; using the default cache duration")
        return DEFAULT_CACHE_TTL_SECONDS
    return max(0, value)


def _location_expiry(url: str) -> float | None:
    """Return the ``expires`` unix timestamp carried by a signed CDN URL."""
    try:
        raw = parse_qs(urlparse(url).query).get("expires", [None])[0]
        return float(raw) if raw is not None else None
    except (TypeError, ValueError):
        return None


class VehicleImageService:
    """Fetch and cache CarImages reference-image URLs for vehicle listings.

    Args:
        api_key: CarImages key (``ci_...``). Defaults to ``CARIMAGES_API_KEY``.
        cache_dir: Optional cache directory. Defaults to ``CARIMAGES_CACHE_DIR``
            or ``~/.cache/carwise/carimages``.
        cache_ttl_seconds: Success-cache duration; zero disables caching.
        timeout_seconds: HTTP request timeout.
        view: Camera angle (front34, front34-r, front, side, side-r, rear34,
            rear34-r, rear).
        width: Requested width in px (200, 400, 800, 1200 or 1536 for full).
        image_format: webp, png or jpg. The free plan only serves WebP.
        color: Optional paint (silver, black, grey, blue, red, white).
        session: Requests-compatible session, injectable for tests.
        clock: Unix-time clock, injectable to test cache expiry.
    """

    def __init__(
        self,
        *,
        api_key: str | None = None,
        cache_dir: str | Path | None = None,
        cache_ttl_seconds: int | None = None,
        timeout_seconds: float = 10.0,
        view: str = "front34",
        width: int = 800,
        image_format: str = "webp",
        color: str | None = None,
        session: Any = None,
        clock: Callable[[], float] = time.time,
    ) -> None:
        self.api_key = (api_key if api_key is not None else os.getenv("CARIMAGES_API_KEY", "")).strip()
        configured_cache = cache_dir or os.getenv("CARIMAGES_CACHE_DIR")
        self.cache_dir = Path(configured_cache).expanduser() if configured_cache else (
            Path.home() / ".cache" / "carwise" / "carimages"
        )
        self.cache_ttl_seconds = _env_ttl() if cache_ttl_seconds is None else int(cache_ttl_seconds)
        if self.cache_ttl_seconds < 0:
            raise ValueError("cache_ttl_seconds must be greater than or equal to zero")
        if timeout_seconds <= 0:
            raise ValueError("timeout_seconds must be positive")
        if width <= 0:
            raise ValueError("width must be positive")
        self.timeout_seconds = float(timeout_seconds)
        self.view = view
        self.width = int(width)
        self.image_format = image_format
        self.color = color
        self.session = session if session is not None else requests.Session()
        self._clock = clock

    def get_reference_image(self, vehicle: Mapping[str, Any]) -> dict[str, Any]:
        """Return image URL/source metadata or a controlled placeholder result."""
        if not isinstance(vehicle, Mapping):
            raise TypeError("vehicle must be a mapping")
        requested = self._vehicle_identity(vehicle)
        make, model = requested["make"], requested["model"]
        if not make or not model:
            return self._unavailable(requested, "invalid_input", "make_and_model_required")
        if not self.api_key:
            return self._unavailable(requested, "unavailable", "api_key_missing")

        # CarImages has no trim parameter; it resolves the closest generation
        # from make + model + year (all fuzzy matched).
        params: dict[str, str] = {
            "make": make,
            "model": model,
            "view": self.view,
            "width": str(self.width),
            "format": self.image_format,
        }
        if requested["year"]:
            params["year"] = requested["year"]
        if self.color:
            params["color"] = self.color

        cache_key = self._cache_key(params)
        cached = self._read_cache(cache_key)
        if cached is not None:
            result = copy.deepcopy(cached)
            result["vehicle"] = requested
            return result

        try:
            response = self._request({**params, "key": self.api_key})
        except requests.Timeout:
            return self._unavailable(requested, "unavailable", "request_timeout")
        except requests.RequestException:
            LOGGER.warning("CarImages request failed")
            return self._unavailable(requested, "unavailable", "request_error")

        status = response.status_code
        if status in _REDIRECT_STATUSES:
            raw_location = response.headers.get("Location")
            location = _valid_http_url(urljoin(API_URL, raw_location)) if raw_location else None
            if location is None:
                return self._unavailable(requested, "unavailable", "malformed_response")
            return self._available(requested, params, response, location, cache_key)
        if status in (401, 403):
            LOGGER.warning("CarImages rejected the credential or domain (HTTP %s)", status)
            return self._unavailable(requested, "unavailable", "auth_error")
        if status == 404:
            return self._unavailable(requested, "unavailable", "vehicle_not_found")
        if status == 429:
            return self._unavailable(requested, "unavailable", "quota_or_rate_limited")
        if 200 <= status < 300:
            # /image never errors for <img> tags; a direct 200 is the generic
            # placeholder (unknown vehicle, quota exceeded or rate limited).
            return self._unavailable(requested, "unavailable", "placeholder_served")
        LOGGER.warning("CarImages request failed with HTTP %s", status)
        return self._unavailable(requested, "unavailable", "http_error")

    def _available(
        self,
        requested: Mapping[str, Any],
        params: Mapping[str, str],
        response: Any,
        location: str,
        cache_key: str,
    ) -> dict[str, Any]:
        metadata: dict[str, Any] = {"width": int(params["width"]), "format": params["format"]}
        for header, field in _RESPONSE_HEADERS.items():
            value = response.headers.get(header)
            if value:
                metadata[field] = value
        result = {
            "image_url": location,
            "thumbnail_url": None,
            "source_url": SOURCE_URL,
            "context_url": SOURCE_URL,
            "provider": PROVIDER,
            "classification": "reference",
            "vehicle": dict(requested),
            "retrieval_status": "available",
            "failure_reason": None,
            "source_metadata": metadata,
            "retrieved_at_utc": datetime.now(timezone.utc).isoformat(),
        }
        now = self._clock()
        expires_at = now + self.cache_ttl_seconds
        url_expiry = _location_expiry(location)
        if url_expiry is not None:
            expires_at = min(expires_at, url_expiry - _EXPIRY_MARGIN_SECONDS)
        if expires_at > now:
            self._write_cache(cache_key, result, expires_at)
        return copy.deepcopy(result)

    def _request(self, params: Mapping[str, str]) -> Any:
        redactor = _QueryKeyRedactingFilter()
        loggers = (
            logging.getLogger("urllib3.connectionpool"),
            logging.getLogger("requests.packages.urllib3.connectionpool"),
        )
        for logger in loggers:
            logger.addFilter(redactor)
        try:
            # Do not follow the redirect: the 302 itself tells us the image
            # exists, and the Location header is the URL we hand to the UI.
            return self.session.get(
                API_URL,
                params=dict(params),
                timeout=self.timeout_seconds,
                allow_redirects=False,
            )
        finally:
            for logger in loggers:
                logger.removeFilter(redactor)

    @staticmethod
    def _vehicle_identity(vehicle: Mapping[str, Any]) -> dict[str, str | None]:
        def clean(value: Any) -> str | None:
            if value is None:
                return None
            text = str(value).strip()
            return text or None

        def clean_year(value: Any) -> str | None:
            text = clean(value)
            if text is None:
                return None
            try:
                return str(int(float(text)))  # "2019.0" -> "2019"
            except ValueError:
                return text

        return {
            "make": clean(vehicle.get("make")),
            "model": clean(vehicle.get("model")),
            "year": clean_year(vehicle.get("year", vehicle.get("reg_year"))),
            "trim": clean(vehicle.get("trim", vehicle.get("version"))),
        }

    @staticmethod
    def _cache_key(params: Mapping[str, str]) -> str:
        canonical = json.dumps(
            {"provider": PROVIDER, **{k: v.casefold() for k, v in params.items()}},
            sort_keys=True,
            separators=(",", ":"),
        )
        return hashlib.sha256(canonical.encode("utf-8")).hexdigest()

    def _cache_path(self, cache_key: str) -> Path:
        return self.cache_dir / f"{cache_key}.json"

    def _read_cache(self, cache_key: str) -> dict[str, Any] | None:
        if self.cache_ttl_seconds == 0:
            return None
        path = self._cache_path(cache_key)
        try:
            entry = json.loads(path.read_text(encoding="utf-8"))
            result = entry["result"]
            if (
                not isinstance(entry, Mapping)
                or not isinstance(result, Mapping)
                or entry.get("expires_at", 0) <= self._clock()
                or result.get("provider") != PROVIDER
                or result.get("retrieval_status") != "available"
                or result.get("classification") != "reference"
                or _valid_http_url(result.get("image_url")) is None
            ):
                path.unlink(missing_ok=True)
                return None
            return dict(result)
        except FileNotFoundError:
            return None
        except (OSError, ValueError, TypeError, KeyError):
            try:
                path.unlink(missing_ok=True)
            except OSError:
                pass
            LOGGER.info("Discarded an unreadable CarImages cache entry")
            return None

    def _write_cache(self, cache_key: str, result: Mapping[str, Any], expires_at: float) -> None:
        if self.cache_ttl_seconds == 0 or result.get("retrieval_status") != "available":
            return
        path = self._cache_path(cache_key)
        entry = {"expires_at": expires_at, "result": result}
        try:
            self.cache_dir.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps(entry, ensure_ascii=False), encoding="utf-8")
        except (OSError, TypeError, ValueError) as exc:
            LOGGER.info("CarImages result was not cached (%s)", type(exc).__name__)

    @staticmethod
    def _unavailable(
        vehicle: Mapping[str, Any], status: str, reason: str
    ) -> dict[str, Any]:
        return {
            "image_url": None,
            "thumbnail_url": None,
            "source_url": None,
            "context_url": None,
            "provider": PROVIDER,
            "classification": "placeholder",
            "vehicle": dict(vehicle),
            "retrieval_status": status,
            "failure_reason": reason,
            "source_metadata": {},
            "retrieved_at_utc": datetime.now(timezone.utc).isoformat(),
        }