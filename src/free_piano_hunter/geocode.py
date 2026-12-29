"""Optional ZIP centroid lookup via the public Zippopotam.us API."""

from __future__ import annotations

import json
from typing import Any

from free_piano_hunter.errors import SourceError
from free_piano_hunter.http import HTTP


def geocode_zip(http: HTTP, zip_code: str, country: str = "us") -> tuple[float, float, dict[str, Any]]:
    url = f"https://api.zippopotam.us/{country}/{zip_code}"
    response = http.get("geocode", url)
    if response["status"] != 200:
        raise SourceError(f"ZIP lookup failed with HTTP {response['status']}")
    try:
        payload = json.loads(response["body"])
    except ValueError as exc:
        raise SourceError("ZIP lookup returned invalid JSON") from exc
    places = payload.get("places") or []
    if not places:
        raise SourceError(f"No coordinates found for ZIP {zip_code}")
    place = places[0]
    try:
        lat = float(place["latitude"])
        lon = float(place["longitude"])
    except (KeyError, TypeError, ValueError) as exc:
        raise SourceError("ZIP lookup response missing coordinates") from exc
    return lat, lon, place
