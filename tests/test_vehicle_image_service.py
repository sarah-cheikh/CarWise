from __future__ import annotations

import json
import logging

import pytest
import requests

from src.services.vehicle_image_service import VehicleImageService


class _Response:
    def __init__(self, payload=None, *, error=None):
        self.payload = payload
        self.error = error

    def raise_for_status(self):
        if self.error:
            raise self.error

    def json(self):
        if isinstance(self.payload, Exception):
            raise self.payload
        return self.payload


class _Session:
    def __init__(self, *responses):
        self.responses = list(responses)
        self.calls = []

    def get(self, url, *, params, timeout):
        self.calls.append({"url": url, "params": dict(params), "timeout": timeout})
        response = self.responses.pop(0)
        if isinstance(response, Exception):
            raise response
        return response


def _vehicle(**updates):
    vehicle = {"make": "Volkswagen", "model": "Golf", "reg_year": 2022}
    vehicle.update(updates)
    return vehicle


def _good_payload():
    return {
        "success": True,
        "images": [
            {"link": "https://images.example/small.jpg", "thumbnailLink": "https://images.example/small-thumb.jpg",
             "contextLink": "https://source.example/small", "width": 320, "height": 180, "mime": "image/jpeg"},
            {"link": "https://images.example/large.jpg", "thumbnailLink": "https://images.example/large-thumb.jpg",
             "contextLink": "https://source.example/large", "width": 1200, "height": 800,
             "byteSize": 145000, "mime": "image/jpeg", "license": "cc_attribute"},
        ],
    }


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


def test_valid_response_selects_largest_image_and_preserves_attribution(tmp_path):
    session = _Session(_Response(_good_payload()))
    service = VehicleImageService(api_key="secret", cache_dir=tmp_path, session=session)

    result = service.get_reference_image(_vehicle(trim="GTI"))

    assert result["retrieval_status"] == "available"
    assert result["classification"] == "reference"
    assert result["provider"] == "CarsXE"
    assert result["image_url"] == "https://images.example/large.jpg"
    assert result["thumbnail_url"] == "https://images.example/large-thumb.jpg"
    assert result["source_url"] == result["context_url"] == "https://source.example/large"
    assert result["vehicle"] == {"make": "Volkswagen", "model": "Golf", "year": "2022", "trim": "GTI"}
    assert result["source_metadata"]["license"] == "cc_attribute"
    assert session.calls[0]["url"] == "https://api.carsxe.com/images"
    assert session.calls[0]["params"]["key"] == "secret"
    assert session.calls[0]["params"]["angle"] == "front"
    assert session.calls[0]["params"]["size"] == "Large"
    assert session.calls[0]["params"]["photoType"] == "exterior"
    assert session.calls[0]["timeout"] > 0


def test_photo_type_is_omitted_without_year_or_trim(tmp_path):
    session = _Session(_Response(_good_payload()))
    service = VehicleImageService(api_key="secret", cache_dir=tmp_path, session=session)

    service.get_reference_image({"make": "Volkswagen", "model": "Golf"})

    params = session.calls[0]["params"]
    assert "year" not in params
    assert "trim" not in params
    assert "photoType" not in params


def test_empty_image_array_returns_unavailable_and_does_not_cache(tmp_path):
    session = _Session(_Response({"success": True, "images": []}))
    service = VehicleImageService(api_key="secret", cache_dir=tmp_path, session=session)

    result = service.get_reference_image(_vehicle())

    assert result["retrieval_status"] == "unavailable"
    assert result["failure_reason"] == "no_usable_images"
    assert result["classification"] == "placeholder"
    assert list(tmp_path.glob("*.json")) == []


def test_missing_or_invalid_image_fields_are_handled_without_crashing(tmp_path):
    payload = {"success": True, "images": [
        {"thumbnailLink": "https://images.example/only-thumb.jpg"},
        {"link": "javascript:alert(1)", "contextLink": "file:///secret"},
        {"link": "https://images.example/usable.jpg", "contextLink": "not a URL"},
    ]}
    service = VehicleImageService(api_key="secret", cache_dir=tmp_path, session=_Session(_Response(payload)))

    result = service.get_reference_image(_vehicle())

    assert result["retrieval_status"] == "available"
    assert result["image_url"] == "https://images.example/usable.jpg"
    assert result["thumbnail_url"] is None
    assert result["source_url"] is None
    assert result["classification"] == "reference"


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


def test_http_error_is_controlled(tmp_path):
    response = _Response(error=requests.HTTPError("HTTP 429"))
    service = VehicleImageService(api_key="secret", cache_dir=tmp_path, session=_Session(response))

    result = service.get_reference_image(_vehicle())

    assert result["failure_reason"] == "http_error"
    assert result["retrieval_status"] == "unavailable"


def test_malformed_json_and_payload_are_controlled(tmp_path):
    service = VehicleImageService(
        api_key="secret", cache_dir=tmp_path,
        session=_Session(_Response(ValueError("bad json"))),
    )
    result = service.get_reference_image(_vehicle())
    assert result["failure_reason"] == "malformed_response"

    service = VehicleImageService(
        api_key="secret", cache_dir=tmp_path,
        session=_Session(_Response({"success": True, "unexpected": []})),
    )
    assert service.get_reference_image(_vehicle())["failure_reason"] == "malformed_response"


def test_successful_response_is_cached_without_credentials_and_cache_hit_skips_http(tmp_path):
    session = _Session(_Response(_good_payload()))
    service = VehicleImageService(
        api_key="top-secret-value", cache_dir=tmp_path, cache_ttl_seconds=3600, session=session,
    )

    first = service.get_reference_image(_vehicle())
    cached_files = list(tmp_path.glob("*.json"))
    assert cached_files
    assert service._read_cache(service._cache_key(service._vehicle_identity(_vehicle()))) is not None
    second = service.get_reference_image(_vehicle())

    assert first == second
    assert first["classification"] == "reference"
    assert len(session.calls) == 1
    assert len(cached_files) == 1
    assert "top-secret-value" not in cached_files[0].read_text(encoding="utf-8")
    assert json.loads(cached_files[0].read_text(encoding="utf-8"))["result"]["image_url"] == first["image_url"]


def test_expired_cache_is_removed_and_refetched(tmp_path):
    now = [100.0]
    session = _Session(_Response(_good_payload()), _Response(_good_payload()))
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
    session = _Session(_Response(_good_payload()))
    service = VehicleImageService(api_key="secret", cache_dir=tmp_path, session=session)
    cache_path = service._cache_path(service._cache_key(service._vehicle_identity(_vehicle())))
    cache_path.parent.mkdir(parents=True, exist_ok=True)
    cache_path.write_text("not json", encoding="utf-8")

    result = service.get_reference_image(_vehicle())

    assert result["retrieval_status"] == "available"
    assert len(session.calls) == 1


def test_api_key_is_not_written_to_logs(tmp_path, caplog):
    key = "carsxe-sensitive-key"
    session = _Session(requests.Timeout(f"request failed for key={key}"))
    service = VehicleImageService(api_key=key, cache_dir=tmp_path, session=session)

    with caplog.at_level(logging.INFO):
        service.get_reference_image(_vehicle())

    assert key not in caplog.text
    assert "request failed for key" not in caplog.text


def test_query_key_is_redacted_from_http_client_debug_logs(tmp_path, caplog):
    key = "carsxe-debug-sensitive-key"

    class LoggingSession(_Session):
        def get(self, url, *, params, timeout):
            logging.getLogger("urllib3.connectionpool").debug(
                'GET %s?key=%s&make=%s', url, params["key"], params["make"],
            )
            return super().get(url, params=params, timeout=timeout)

    session = LoggingSession(_Response(_good_payload()))
    service = VehicleImageService(api_key=key, cache_dir=tmp_path, session=session)

    with caplog.at_level(logging.DEBUG, logger="urllib3.connectionpool"):
        service.get_reference_image(_vehicle())

    assert key not in caplog.text
    assert "[REDACTED]" in caplog.text
