"""Timezone-aware timestamps."""

from __future__ import annotations

import re
from datetime import datetime, timezone, tzinfo
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError


def zone(name: str) -> tzinfo:
    """Return a tzinfo for an IANA name.

    Android/Termux often has no system zoneinfo database. If the requested
    zone and UTC are both missing, fall back to datetime.timezone.utc so a
    scan does not crash with ZoneInfoNotFoundError.
    """
    candidates: list[str] = []
    requested = (name or "UTC").strip() or "UTC"
    for candidate in (requested, "UTC", "Etc/UTC"):
        if candidate not in candidates:
            candidates.append(candidate)
    for candidate in candidates:
        try:
            return ZoneInfo(candidate)
        except (ZoneInfoNotFoundError, ValueError, OSError, KeyError):
            continue
    return timezone.utc


def now_iso(tz_name: str) -> str:
    return datetime.now(zone(tz_name)).isoformat(timespec="seconds")


def parse_time(value: str | None, tz_name: str) -> datetime | None:
    if not value:
        return None
    tz = zone(tz_name)
    try:
        cleaned = re.sub(r"([+-]\d{2})(\d{2})$", r"\1:\2", value.replace("Z", "+00:00"))
        parsed = datetime.fromisoformat(cleaned)
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=tz)
        return parsed.astimezone(tz)
    except ValueError:
        return None


def age_label(value: str | None, tz_name: str) -> str | None:
    parsed = parse_time(value, tz_name)
    if not parsed:
        return None
    hours = max(0.0, (datetime.now(zone(tz_name)) - parsed).total_seconds() / 3600)
    if hours < 1:
        return f"{int(hours * 60)} minutes ago"
    if hours < 48:
        return f"{int(hours)} hours ago"
    return f"{int(hours / 24)} days ago"
