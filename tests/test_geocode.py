import pytest

from stealthmap.core.geocode import GeocodingError, parse_places, search_places


def test_parse_places_valid() -> None:
    items = [
        {"display_name": "Puerta del Sol, Madrid", "lat": "40.4169", "lon": "-3.7035"},
        {"display_name": "Plaza Mayor", "lat": 40.4156, "lon": -3.7074},
    ]
    places = parse_places(items)
    assert len(places) == 2
    assert places[0].name == "Puerta del Sol, Madrid"
    assert places[0].lat == pytest.approx(40.4169)
    assert places[1].lon == pytest.approx(-3.7074)


def test_parse_places_skips_invalid_entries() -> None:
    items = [
        {"display_name": "", "lat": "1.0", "lon": "2.0"},
        {"lat": "1.0", "lon": "2.0"},
        {"display_name": "Sin coordenadas"},
        "no-es-un-diccionario",
        {"display_name": "Valid", "lat": "10", "lon": "20"},
    ]
    places = parse_places(items)
    assert len(places) == 1
    assert places[0].name == "Valid"


def test_search_places_empty_query_returns_empty_list() -> None:
    assert search_places("   ") == []


def test_parse_places_rejects_non_list(monkeypatch: pytest.MonkeyPatch) -> None:
    class FakeResponse:
        def read(self) -> bytes:
            return b'{"error": true}'

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

    monkeypatch.setattr(
        "urllib.request.urlopen", lambda request, timeout: FakeResponse()
    )
    with pytest.raises(GeocodingError):
        search_places("madrid")
