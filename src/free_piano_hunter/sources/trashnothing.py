"""Optional Trash Nothing public group browse pages.

Public posts can include approximate coordinates and timestamps in embedded data.
This module reads those pages only. It does not log in or bypass access checks.
"""

from __future__ import annotations

import re
from datetime import datetime, timezone
from typing import Any
from urllib.parse import urlencode, urljoin

from bs4 import BeautifulSoup

from free_piano_hunter.config import AppConfig
from free_piano_hunter.errors import SourceError
from free_piano_hunter.geo import haversine_miles
from free_piano_hunter.http import HTTP
from free_piano_hunter.sources.htmlutil import clean, listing, require_slug
from free_piano_hunter.timeutil import age_label

SEARCH_TERMS = [
    "",
    "piano",
    "keyboard",
    "yamaha",
    "casio",
    "roland",
    "korg",
    "kawai",
    "clavinova",
    "privia",
    "alesis",
    "donner",
    "weighted",
    "88",
    "synth",
]


def trashnothing_urls(group_slug: str) -> list[str]:
    group = require_slug(group_slug, "location.trashnothing_group or location.city_slug")
    base = f"https://trashnothing.com/{group}/browse"
    urls = []
    for term in SEARCH_TERMS:
        urls.append(base + ("?" + urlencode({"search": term}) if term else ""))
    return urls


def parse_trashnothing(body: str, url: str, cfg: AppConfig) -> list[dict[str, Any]]:
    soup = BeautifulSoup(body, "html.parser")
    head = soup.select_one(".location-name")
    container = soup.select_one("#results-container")
    if head is None and container is None:
        raise SourceError("Trash Nothing did not return a public group browse page: " + url)
    anchors = soup.select("a.post-list-item")
    if not anchors:
        text = soup.get_text(" ", strip=True)
        if "No posts found" in text:
            return []
        if container is not None and not clean(container.get_text()):
            return []
        raise SourceError("Trash Nothing results could not be parsed: " + url)
    rows: list[dict[str, Any]] = []
    tz_name = cfg.location.timezone
    for anchor in anchors:
        match = re.search(r"/post/(\d+)", anchor.get("href", ""))
        if not match:
            continue
        listing_id = match.group(1)
        title_el = anchor.select_one(".post-title")
        if title_el:
            for hidden in title_el.select(".sr-only"):
                hidden.decompose()
        title = clean(title_el.get_text(" ", strip=True)) if title_el else ""
        if not title:
            raise SourceError("Trash Nothing post is missing its title: " + url)
        classes = anchor.get("class") or []
        if "offer" not in classes:
            continue
        snippet = anchor.select_one(".post-snippet")
        description = clean(snippet.get_text(" ", strip=True)) if snippet else ""
        location_match = re.search(r"\(([^()]*)\)\s*$", title)
        location = location_match.group(1) if location_match else None
        href = (anchor.get("href") or "").split("?")[0]
        item = listing(
            "trashnothing",
            listing_id,
            title,
            0,
            location,
            urljoin("https://trashnothing.com", href),
        )
        item["description"] = description
        item["free_confirmed"] = True
        item["_potential"] = True
        date_el = anchor.select_one(".post-date")
        if date_el:
            item["age"] = clean(date_el.get_text())
        item["image_urls"] = [img["src"] for img in anchor.select("img[src]")][:2]
        pos = body.find("post_id:" + listing_id + ",")
        while pos >= 0:
            end = body.find(",photos:", pos)
            segment = body[pos:end] if end >= 0 and end - pos < 20000 else ""
            coords = re.search(
                r',date:"([^"]+)",type:"[^"]+",latitude:(-?\d+(?:\.\d+)?|null),longitude:(-?\d+(?:\.\d+)?|null)',
                segment,
            )
            if coords:
                try:
                    posted = datetime.fromisoformat(coords.group(1))
                    if posted.tzinfo is None:
                        posted = posted.replace(tzinfo=timezone.utc)
                    item["posted"] = posted.isoformat(timespec="seconds")
                    item["age"] = age_label(item["posted"], tz_name)
                    if (
                        coords.group(2) != "null"
                        and coords.group(3) != "null"
                        and cfg.location.has_coordinates
                    ):
                        lat, lon = float(coords.group(2)), float(coords.group(3))
                        item["lat"], item["lon"] = lat, lon
                        item["distance_miles"] = haversine_miles(
                            cfg.location.lat, cfg.location.lon, lat, lon
                        )
                except ValueError:
                    pass
                break
            pos = body.find("post_id:" + listing_id + ",", pos + 1)
        rows.append(item)
    return rows


def collect_trashnothing(http: HTTP, cfg: AppConfig) -> tuple[dict[str, dict[str, Any]], dict[str, Any]]:
    group = cfg.location.trashnothing_group or cfg.location.city_slug
    urls = trashnothing_urls(group)
    status: dict[str, Any] = {"status": "ok", "errors": [], "searches": []}
    found: dict[str, dict[str, Any]] = {}
    success = 0
    for url in urls:
        if "trashnothing" in http.blocked:
            break
        try:
            response = http.get("trashnothing", url)
            if response["status"] != 200:
                raise SourceError(f"HTTP {response['status']} for {url}")
            rows = parse_trashnothing(response["body"], url, cfg)
            success += 1
            status["searches"].append({"url": url, "results": len(rows)})
            for row in rows:
                found.setdefault(row["key"], row)
        except Exception as exc:
            status["errors"].append(str(exc))
    if status["errors"]:
        status["status"] = "partial" if success else "failed"
    status["results"] = len(found)
    return found, status
