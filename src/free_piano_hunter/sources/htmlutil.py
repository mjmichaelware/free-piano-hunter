"""Shared helpers for public HTML listing pages."""

from __future__ import annotations

import re
from typing import Any, Iterator


FREE_NOISE_RE = re.compile(
    r"\b(?:free\s+(?:home\s+)?(?:delivery|shipping|install(?:ation)?|tuning|lessons?)|hands.free)\b",
    re.I,
)
SAYS_FREE_RE = re.compile(r"\bfree\b|\bgiveaway\b|\bgiving\s+away\b", re.I)


def clean(text: str | None) -> str:
    return re.sub(r"\s+", " ", text or "").strip()


def numeric(value: Any) -> int | float | None:
    if value is None:
        return None
    if isinstance(value, str) and value.strip().lower() == "free":
        return 0
    try:
        number = float(str(value).replace("$", "").replace(",", "").strip())
        return int(number) if number.is_integer() else number
    except ValueError:
        return None


def walk(obj: Any) -> Iterator[Any]:
    if isinstance(obj, dict):
        yield obj
        for value in obj.values():
            yield from walk(value)
    elif isinstance(obj, list):
        for value in obj:
            yield from walk(value)


def listing(
    source: str,
    listing_id: str,
    title: str,
    price: int | float | None,
    location: str | None,
    url: str,
) -> dict[str, Any]:
    return {
        "source": source,
        "id": str(listing_id),
        "key": f"{source}:{listing_id}",
        "title": title,
        "price": price,
        "location": location or None,
        "distance_miles": None,
        "posted": None,
        "age": None,
        "url": url,
        "image_urls": [],
        "description": "",
        "attributes": [],
        "free_confirmed": False,
    }


def says_free(text: str) -> bool:
    cleaned = FREE_NOISE_RE.sub("", text or "")
    return bool(SAYS_FREE_RE.search(cleaned))


def require_slug(value: str, label: str) -> str:
    slug = (value or "").strip().strip("/")
    if not slug:
        raise ValueError(f"Set {label} before enabling this source.")
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,80}", slug):
        raise ValueError(f"{label} must be a city or group slug, not a full URL.")
    return slug
