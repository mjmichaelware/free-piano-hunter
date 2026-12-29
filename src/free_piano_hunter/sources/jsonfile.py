"""Ingest listings from a user-provided JSON file."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from free_piano_hunter.config import AppConfig
from free_piano_hunter.errors import SourceError
from free_piano_hunter.geo import haversine_miles


def load_json_listings(path: str | Path, cfg: AppConfig) -> list[dict[str, Any]]:
    file_path = Path(path).expanduser()
    if not file_path.exists():
        raise SourceError(f"JSON listings file not found: {file_path}")
    try:
        payload = json.loads(file_path.read_text(encoding="utf-8"))
    except ValueError as exc:
        raise SourceError(f"Invalid JSON in {file_path}: {exc}") from exc
    if isinstance(payload, dict):
        rows = payload.get("listings") or payload.get("candidates") or payload.get("items")
    else:
        rows = payload
    if not isinstance(rows, list):
        raise SourceError("JSON file must be a list of listings or an object with a listings array")
    out: list[dict[str, Any]] = []
    for index, row in enumerate(rows):
        if not isinstance(row, dict):
            raise SourceError(f"Listing {index} is not an object")
        listing_id = str(row.get("id") or row.get("key") or index)
        source = str(row.get("source") or "json")
        key = str(row.get("key") or f"{source}:{listing_id}")
        item = {
            "source": source,
            "id": listing_id,
            "key": key if ":" in key else f"{source}:{listing_id}",
            "title": row.get("title") or "",
            "description": row.get("description") or row.get("body") or "",
            "price": row.get("price"),
            "price_label": row.get("price_label"),
            "free_confirmed": bool(row.get("free_confirmed") or row.get("price") == 0),
            "location": row.get("location"),
            "lat": row.get("lat"),
            "lon": row.get("lon"),
            "distance_miles": row.get("distance_miles"),
            "posted": row.get("posted"),
            "url": row.get("url") or "",
            "image_urls": row.get("image_urls") or row.get("images") or [],
            "category": row.get("category") or "json",
            "attributes": row.get("attributes") or [],
        }
        if item["distance_miles"] is None and item["lat"] is not None and item["lon"] is not None and cfg.location.has_coordinates:
            try:
                item["distance_miles"] = haversine_miles(
                    cfg.location.lat, cfg.location.lon, float(item["lat"]), float(item["lon"])
                )
            except (TypeError, ValueError):
                pass
        if not item["title"]:
            raise SourceError(f"Listing {index} is missing a title")
        out.append(item)
    return out
