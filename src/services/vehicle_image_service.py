"""Retrieve attributed representative vehicle images from CarsXE.

CarsXE results are reference images for a make/model, never photographs of the
specific listing being assessed. This service returns URLs and source metadata;
it does not download or redistribute image bytes.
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
from urllib.parse import urlparse

import requests


LOGGER = logging.getLogger(__name__)
API_URL = "https://api.carsxe.com/images"
DEFAULT_CACHE_TTL_SECONDS = 24 * 60 * 60
_IMAGE_METADATA_FIELDS = (
    "mime", "width", "height", "byteSize", "accentColor", "license", "licenseUrl",
)
_QUERY_KEY_PATTERN = re.compile(r"(?i)([?&]key=)[^&\s\"']+")


class _QueryKeyRedactingFilter(logging.Filter):
    """Redact CarsXE's query credential from common HTTP-client debug logs."""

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
    raw = os.getenv("CARSXE_CACHE_TTL_SECONDS")
    if raw is None:
        return DEFAULT_CACHE_TTL_SECONDS
    try:
        value = int(raw)
    except (TypeError, ValueError):
        LOGGER.warning("Invalid CARSXE_CACHE_TTL_SECONDS; using the default cache duration")
        return DEFAULT_CACHE_TTL_SECONDS
    return max(0, value)


class VehicleImageService:
    """Fetch and cache CarsXE reference-image metadata for vehicle listings.

    Args:
        api_key: CarsXE credential. Defaults to ``CARSXE_API_KEY``.
        cache_dir: Optional cache directory. Defaults to ``CARSXE_CACHE_DIR``
            or the user's ``~/.cache/carwise/vehicle_images`` directory.
        cache_ttl_seconds: Success-cache duration; zero disables caching.
        timeout_seconds: HTTP request timeout.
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
        session: Any = None,
        clock: Callable[[], float] = time.time,
    ) -> None:
        self.api_key = (api_key if api_key is not None else os.getenv("CARSXE_API_KEY", "")).strip()
        configured_cache = cache_dir or os.getenv("CARSXE_CACHE_DIR")
        self.cache_dir = Path(configured_cache).expanduser() if configured_cache else (
            Path.home() / ".cache" / "carwise" / "vehicle_images"
        )
        self.cache_ttl_seconds = _env_ttl() if cache_ttl_seconds is None else int(cache_ttl_seconds)
        if self.cache_ttl_seconds < 0:
            raise ValueError("cache_ttl_seconds must be greater than or equal to zero")
        if timeout_seconds <= 0:
            raise ValueError("timeout_seconds must be positive")
        self.timeout_seconds = float(timeout_seconds)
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

        cache_key = self._cache_key(requested)
        cached = self._read_cache(cache_key)
        if cached is not None:
            return copy.deepcopy(cached)

        params: dict[str, str] = {
            "key": self.api_key,
            "make": make,
            "model": model,
            "angle": "front",
            "size": "Large",
            "format": "json",
        }
        if requested["year"]:
            params["year"] = requested["year"]
        if requested["trim"]:
            params["trim"] = requested["trim"]
        # CarsXE only accepts photoType with year, make, model, and trim.
        if requested["year"] and requested["trim"]:
            params["photoType"] = "exterior"

        try:
            response = self._request(params)
        except requests.Timeout:
            return self._unavailable(requested, "unavailable", "request_timeout")
        except requests.HTTPError:
            LOGGER.warning("CarsXE image request failed with an HTTP error")
            return self._unavailable(requested, "unavailable", "http_error")
        except requests.RequestException:
            LOGGER.warning("CarsXE image request failed")
            return self._unavailable(requested, "unavailable", "request_error")
        try:
            payload = response.json()
        except (ValueError, TypeError):
            LOGGER.warning("CarsXE returned a malformed image response")
            return self._unavailable(requested, "unavailable", "malformed_response")

        if not isinstance(payload, Mapping):
            return self._unavailable(requested, "unavailable", "malformed_response")
        if payload.get("success") is False:
            return self._unavailable(requested, "unavailable", "provider_error")
        raw_images = payload.get("images")
        if not isinstance(raw_images, list):
            reason = "provider_no_images" if payload.get("success") is False else "malformed_response"
            return self._unavailable(requested, "unavailable", reason)

        candidates = [self._parse_image(item) for item in raw_images if isinstance(item, Mapping)]
        candidates = [item for item in candidates if item is not None]
        if not candidates:
            return self._unavailable(requested, "unavailable", "no_usable_images")
        selected = max(candidates, key=self._image_size_score)
        result = {
            "image_url": selected["image_url"],
            "thumbnail_url": selected["thumbnail_url"],
            "source_url": selected["source_url"],
            "context_url": selected["source_url"],
            "provider": "CarsXE",
            "classification": "reference",
            "vehicle": requested,
            "retrieval_status": "available",
            "failure_reason": None,
            "source_metadata": selected["source_metadata"],
            "retrieved_at_utc": datetime.now(timezone.utc).isoformat(),
        }
        self._write_cache(cache_key, result)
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
            response = self.session.get(API_URL, params=dict(params), timeout=self.timeout_seconds)
            response.raise_for_status()
            return response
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

        return {
            "make": clean(vehicle.get("make")),
            "model": clean(vehicle.get("model")),
            "year": clean(vehicle.get("year", vehicle.get("reg_year"))),
            "trim": clean(vehicle.get("trim", vehicle.get("version"))),
        }

    @staticmethod
    def _parse_image(raw: Mapping[str, Any]) -> dict[str, Any] | None:
        image_url = _valid_http_url(raw.get("link"))
        if image_url is None:
            return None
        thumbnail = _valid_http_url(raw.get("thumbnailLink"))
        source = _valid_http_url(raw.get("contextLink"))
        metadata = {key: raw[key] for key in _IMAGE_METADATA_FIELDS if key in raw}
        return {
            "image_url": image_url,
            "thumbnail_url": thumbnail,
            "source_url": source,
            "source_metadata": metadata,
        }

    @staticmethod
    def _image_size_score(image: Mapping[str, Any]) -> tuple[int, int, int]:
        metadata = image.get("source_metadata", {})
        try:
            width = max(0, int(metadata.get("width", 0)))
            height = max(0, int(metadata.get("height", 0)))
        except (TypeError, ValueError, OverflowError):
            width = height = 0
        try:
            byte_size = max(0, int(metadata.get("byteSize", 0)))
        except (TypeError, ValueError, OverflowError):
            byte_size = 0
        return width * height, min(width, height), byte_size

    @staticmethod
    def _cache_key(vehicle: Mapping[str, Any]) -> str:
        canonical = json.dumps(
            {key: (value.casefold() if isinstance(value, str) else value) for key, value in vehicle.items()},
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
            LOGGER.info("Discarded an unreadable CarsXE image cache entry")
            return None

    def _write_cache(self, cache_key: str, result: Mapping[str, Any]) -> None:
        if self.cache_ttl_seconds == 0 or result.get("retrieval_status") != "available":
            return
        path = self._cache_path(cache_key)
        entry = {"expires_at": self._clock() + self.cache_ttl_seconds, "result": result}
        try:
            self.cache_dir.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps(entry, ensure_ascii=False), encoding="utf-8")
        except (OSError, TypeError, ValueError) as exc:
            LOGGER.info("CarsXE image result was not cached (%s)", type(exc).__name__)

    @staticmethod
    def _unavailable(
        vehicle: Mapping[str, Any], status: str, reason: str
    ) -> dict[str, Any]:
        return {
            "image_url": None,
            "thumbnail_url": None,
            "source_url": None,
            "context_url": None,
            "provider": "CarsXE",
            "classification": "placeholder",
            "vehicle": dict(vehicle),
            "retrieval_status": status,
            "failure_reason": reason,
            "source_metadata": {},
            "retrieved_at_utc": datetime.now(timezone.utc).isoformat(),
        }
