from __future__ import annotations

import json
import logging

import pytest
import requests

from src.services.vehicle_image_service import API_URL, SOURCE_URL, VehicleImageService


class _Response:
    def __init__(self, *, status_code=302, headers=None):
        self.status_code = status_code
        self.headers = (
            {"Location": "https://cdn.example/vehicle.webp?expires=9999999999"}
            if headers is None else headers
        )


class _Session:
    def __init__(self, *responses):
        self.responses = list(responses)
        self.calls = []

    def get(self, url, *, params, timeout, allow_redirects=True):
        self.calls.append({
            "url": url,
            "params": dict(params),
            "timeout": timeout,
            "allow_redirects": allow_redirects,
        })
        response = self.responses.pop(0)
        if isinstance(response, Exception):
            raise response
        return response


def _vehicle(**updates):
    vehicle = {"make": "Volkswagen", "model": "Golf", "reg_year": 2022}
    vehicle.update(updates)
    return vehicle


def test_missing_api_key_returns_controlled_placeholder_without_request(tmp_path):
    session = _Session()
    service = VehicleImageService(api_key="", cache_dir=tmp_path, session=session)

    result = service.get_reference_image(_vehicle())

    assert result["retrieval_status"] == "unavailable"
    assert result["classification"] == "placeholder"
    assert result["failure_reason"] == "api_key_missing"
    assert result["image_url"] is None
    assert session.calls == []


@pytest.mark.parametrize("vehicle", [{"model": "Golf"}, {"make": "Volkswagen"}, {}])
def test_missing_make_or_model_returns_invalid_input_without_request(tmp_path, vehicle):
    session = _Session()
    service = VehicleImageService(api_key="secret", cache_dir=tmp_path, session=session)

    result = service.get_reference_image(vehicle)

    assert result["retrieval_status"] == "invalid_input"
    assert result["failure_reason"] == "make_and_model_required"
    assert result["classification"] == "placeholder"
    assert session.calls == []


def test_redirect_response_returns_reference_image_and_records_no_follow(tmp_path):
    session = _Session(_Response(headers={
        "Location": "https://cdn.example/golf.webp?expires=9999999999",
        "X-CI-View": "front34",
        "X-CI-Color": "blue",
    }))
    service = VehicleImageService(api_key="secret", cache_dir=tmp_path, session=session)

    result = service.get_reference_image(_vehicle(trim="GTI"))

    assert result["retrieval_status"] == "available"
    assert result["classification"] == "reference"
    assert result["provider"] == "CarImages"
    assert result["image_url"] == "https://cdn.example/golf.webp?expires=9999999999"
    assert result["thumbnail_url"] is None
    assert result["source_url"] == result["context_url"] == SOURCE_URL
    assert result["vehicle"] == {"make": "Volkswagen", "model": "Golf", "year": "2022", "trim": "GTI"}
    assert result["source_metadata"]["view"] == "front34"
    assert result["source_metadata"]["color"] == "blue"
    call = session.calls[0]
    assert call["url"] == API_URL
    assert call["params"]["key"] == "secret"
    assert call["params"]["make"] == "Volkswagen"
    assert call["params"]["model"] == "Golf"
    assert call["params"]["year"] == "2022"
    assert "trim" not in call["params"]
    assert call["allow_redirects"] is False
    assert call["timeout"] > 0


def test_year_is_omitted_when_missing(tmp_path):
    session = _Session(_Response())
    service = VehicleImageService(api_key="secret", cache_dir=tmp_path, session=session)

    service.get_reference_image({"make": "Volkswagen", "model": "Golf"})

    assert "year" not in session.calls[0]["params"]


def test_placeholder_response_is_unavailable_and_not_cached(tmp_path):
    session = _Session(_Response(status_code=200, headers={}))
    service = VehicleImageService(api_key="secret", cache_dir=tmp_path, session=session)

    result = service.get_reference_image(_vehicle())

    assert result["retrieval_status"] == "unavailable"
    assert result["failure_reason"] == "placeholder_served"
    assert result["classification"] == "placeholder"
    assert list(tmp_path.glob("*.json")) == []


@pytest.mark.parametrize(
    "headers",
    [{}, {"Location": "javascript:alert(1)"}, {"Location": "file:///secret"}],
)
def test_missing_or_invalid_redirect_location_is_handled_safely(tmp_path, headers):
    service = VehicleImageService(
        api_key="secret", cache_dir=tmp_path,
        session=_Session(_Response(headers=headers)),
    )

    result = service.get_reference_image(_vehicle())

    assert result["retrieval_status"] == "unavailable"
    assert result["failure_reason"] == "malformed_response"
    assert result["image_url"] is None
    assert result["classification"] == "placeholder"


@pytest.mark.parametrize(
    ("failure", "expected"),
    [
        (requests.Timeout("request timed out"), "request_timeout"),
        (requests.ConnectionError("connection failed"), "request_error"),
    ],
)
def test_transport_failures_are_controlled(tmp_path, failure, expected):
    service = VehicleImageService(api_key="secret", cache_dir=tmp_path, session=_Session(failure))

    result = service.get_reference_image(_vehicle())

    assert result["retrieval_status"] == "unavailable"
    assert result["failure_reason"] == expected
    assert result["image_url"] is None


@pytest.mark.parametrize(
    ("status", "expected"),
    [(401, "auth_error"), (403, "auth_error"), (404, "vehicle_not_found"),
     (429, "quota_or_rate_limited"), (500, "http_error")],
)
def test_http_status_errors_are_controlled(tmp_path, status, expected):
    service = VehicleImageService(
        api_key="secret", cache_dir=tmp_path,
        session=_Session(_Response(status_code=status, headers={})),
    )

    result = service.get_reference_image(_vehicle())

    assert result["failure_reason"] == expected
    assert result["retrieval_status"] == "unavailable"


def test_successful_response_is_cached_without_credentials_and_cache_hit_skips_http(tmp_path):
    session = _Session(_Response())
    service = VehicleImageService(
        api_key="top-secret-value", cache_dir=tmp_path, cache_ttl_seconds=3600, session=session,
    )

    first = service.get_reference_image(_vehicle())
    cached_files = list(tmp_path.glob("*.json"))
    assert cached_files
    cache_params = dict(session.calls[0]["params"])
    cache_params.pop("key")
    assert service._read_cache(service._cache_key(cache_params)) is not None
    second = service.get_reference_image(_vehicle())

    assert first == second
    assert first["classification"] == "reference"
    assert len(session.calls) == 1
    assert len(cached_files) == 1
    assert "top-secret-value" not in cached_files[0].read_text(encoding="utf-8")
    assert json.loads(cached_files[0].read_text(encoding="utf-8"))["result"]["image_url"] == first["image_url"]


def test_expired_cache_is_removed_and_refetched(tmp_path):
    now = [100.0]
    session = _Session(_Response(), _Response())
    service = VehicleImageService(
        api_key="secret", cache_dir=tmp_path, cache_ttl_seconds=10,
        session=session, clock=lambda: now[0],
    )
    service.get_reference_image(_vehicle())
    now[0] = 111.0

    result = service.get_reference_image(_vehicle())

    assert result["retrieval_status"] == "available"
    assert len(session.calls) == 2


def test_corrupted_cache_entry_is_discarded_and_refetched(tmp_path):
    session = _Session(_Response())
    service = VehicleImageService(api_key="secret", cache_dir=tmp_path, session=session)
    cache_path = service._cache_path(service._cache_key({
        "make": "Volkswagen", "model": "Golf", "view": "front34",
        "width": "800", "format": "webp", "year": "2022",
    }))
    cache_path.parent.mkdir(parents=True, exist_ok=True)
    cache_path.write_text("not json", encoding="utf-8")

    result = service.get_reference_image(_vehicle())

    assert result["retrieval_status"] == "available"
    assert len(session.calls) == 1


def test_api_key_is_not_written_to_logs(tmp_path, caplog):
    key = "carimages-sensitive-key"
    session = _Session(requests.Timeout(f"request failed for key={key}"))
    service = VehicleImageService(api_key=key, cache_dir=tmp_path, session=session)

    with caplog.at_level(logging.INFO):
        service.get_reference_image(_vehicle())

    assert key not in caplog.text
    assert "request failed for key" not in caplog.text


def test_query_key_is_redacted_from_http_client_debug_logs(tmp_path, caplog):
    key = "carimages-debug-sensitive-key"

    class LoggingSession(_Session):
        def get(self, url, *, params, timeout, allow_redirects=True):
            logging.getLogger("urllib3.connectionpool").debug(
                "GET %s?key=%s&make=%s", url, params["key"], params["make"],
            )
            return super().get(url, params=params, timeout=timeout, allow_redirects=allow_redirects)

    session = LoggingSession(_Response())
    service = VehicleImageService(api_key=key, cache_dir=tmp_path, session=session)

    with caplog.at_level(logging.DEBUG, logger="urllib3.connectionpool"):
        service.get_reference_image(_vehicle())

    assert key not in caplog.text
    assert "[REDACTED]" in caplog.text
