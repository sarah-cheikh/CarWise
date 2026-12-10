from __future__ import annotations

from app.components import vehicle_banner


class _FakeStreamlit:
    def __init__(self, *, image_error: bool = False):
        self.images = []
        self.captions = []
        self.image_error = image_error

    def image(self, source, **kwargs):
        self.images.append((source, kwargs))
        if self.image_error:
            self.image_error = False
            raise RuntimeError("image could not be rendered")

    def caption(self, text):
        self.captions.append(text)

    def markdown(self, *_args, **_kwargs):
        pass


def test_vehicle_photo_uses_local_car_illustration_when_reference_is_unavailable(monkeypatch):
    fake = _FakeStreamlit()
    monkeypatch.setattr(vehicle_banner, "st", fake)

    vehicle_banner.render_vehicle_photo(
        {"retrieval_status": "unavailable"},
        {"make": "Toyota", "model": "Corolla", "year": 2022},
    )

    assert fake.images[0][0] == str(vehicle_banner.PLACEHOLDER_SVG)
    assert "vehicle-specific photo is unavailable" in fake.captions[0]


def test_vehicle_photo_falls_back_when_remote_image_rendering_fails(monkeypatch):
    fake = _FakeStreamlit(image_error=True)
    monkeypatch.setattr(vehicle_banner, "st", fake)

    vehicle_banner.render_vehicle_photo(
        {"retrieval_status": "available", "image_url": "https://cdn.example/expired.webp"},
        {"make": "Toyota", "model": "Corolla", "year": 2022},
    )

    assert fake.images[0][0] == "https://cdn.example/expired.webp"
    assert fake.images[1][0] == str(vehicle_banner.PLACEHOLDER_SVG)
    assert "vehicle-specific photo is unavailable" in fake.captions[0]
