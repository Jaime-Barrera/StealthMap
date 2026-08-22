from __future__ import annotations

import json
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass

NOMINATIM_URL = "https://nominatim.openstreetmap.org/search"
USER_AGENT = "StealthMap/1.0 (GPS location tools)"
DEFAULT_COUNTRY = "mx"


@dataclass(frozen=True)
class Place:
    name: str
    lat: float
    lon: float


class GeocodingError(Exception):
    pass


def parse_places(items: list[dict]) -> list[Place]:
    places: list[Place] = []
    for item in items:
        if not isinstance(item, dict):
            continue
        try:
            name = str(item.get("display_name", "")).strip()
            lat = float(item["lat"])
            lon = float(item["lon"])
        except (KeyError, TypeError, ValueError):
            continue
        if name:
            places.append(Place(name=name, lat=lat, lon=lon))
    return places


def search_places(
    query: str,
    limit: int = 6,
    timeout_s: float = 10.0,
    country_codes: str | None = DEFAULT_COUNTRY,
) -> list[Place]:
    clean_query = query.strip()
    if not clean_query:
        return []
    params: dict[str, str] = {
        "format": "jsonv2",
        "q": clean_query,
        "limit": str(limit),
        "accept-language": "en",
    }
    if country_codes:
        params["countrycodes"] = country_codes
    encoded = urllib.parse.urlencode(params)
    request = urllib.request.Request(
        f"{NOMINATIM_URL}?{encoded}",
        headers={"User-Agent": USER_AGENT},
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout_s) as response:
            payload = response.read().decode("utf-8")
    except urllib.error.HTTPError as exc:
        raise GeocodingError(
            f"The search service returned HTTP error {exc.code}."
        ) from exc
    except urllib.error.URLError as exc:
        raise GeocodingError(
            "Could not reach the search service. Check your internet connection."
        ) from exc
    except TimeoutError as exc:
        raise GeocodingError(
            "The search took too long to respond. Please try again."
        ) from exc
    try:
        data = json.loads(payload)
    except json.JSONDecodeError as exc:
        raise GeocodingError(
            "The search service returned an invalid response."
        ) from exc
    if not isinstance(data, list):
        raise GeocodingError("Unexpected response format from the search service.")
    return parse_places(data)
