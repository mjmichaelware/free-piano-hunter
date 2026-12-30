"""Optional OfferUp public category pages.

OfferUp search pages embed listing JSON in __NEXT_DATA__. Individual item pages
often return HTTP 403 to plain clients, so this module reads category pages only.
It does not log in, bypass bot checks, or scrape credentials.
"""

from __future__ import annotations

import json
from typing import Any

from bs4 import BeautifulSoup

from free_piano_hunter.config import AppConfig
from free_piano_hunter.errors import SourceError
from free_piano_hunter.http import HTTP
from free_piano_hunter.sources.htmlutil import listing, numeric, require_slug, says_free, walk


def offerup_urls(city_slug: str) -> list[str]:
    city = require_slug(city_slug, "location.offerup_city or location.city_slug")
    return [
        f"https://offerup.com/c/musical-instruments/music-keyboard/in/{city}",
        f"https://offerup.com/c/musical-instruments/in/{city}",
        f"https://offerup.com/t/free/in/{city}",
    ]


def parse_offerup(body: str, url: str) -> list[dict[str, Any]]:
    soup = BeautifulSoup(body, "html.parser")
    tag = soup.find("script", id="__NEXT_DATA__")
    if not tag:
        raise SourceError("OfferUp listing data not found: " + url)
    try:
        data = json.loads(tag.string or tag.get_text() or "")
    except ValueError as exc:
        raise SourceError("OfferUp listing data was not valid JSON: " + url) from exc
    rows: list[dict[str, Any]] = []
    for obj in walk(data):
        if not isinstance(obj, dict) or obj.get("__typename") != "ModularFeedListing":
            continue
        listing_id, title = obj.get("listingId"), obj.get("title")
        if not listing_id or not title:
            raise SourceError("OfferUp listing is missing its id or title")
        price = numeric(obj.get("price"))
        item = listing(
            "offerup",
            str(listing_id),
            str(title),
            price,
            obj.get("locationName"),
            f"https://offerup.com/item/detail/{listing_id}",
        )
        free_wording = says_free(str(title))
        item["free_confirmed"] = price == 0 or (price in (1, None) and free_wording)
        item["_potential"] = price in (0, 1, None) or free_wording
        image = obj.get("image") or {}
        if isinstance(image, dict) and image.get("url"):
            item["image_urls"] = [image["url"]]
        rows.append(item)
    return rows


def collect_offerup(http: HTTP, cfg: AppConfig) -> tuple[dict[str, dict[str, Any]], dict[str, Any]]:
    city = cfg.location.offerup_city or cfg.location.city_slug
    urls = offerup_urls(city)
    status: dict[str, Any] = {"status": "ok", "errors": [], "searches": []}
    found: dict[str, dict[str, Any]] = {}
    success = 0
    for url in urls:
        if "offerup" in http.blocked:
            break
        try:
            response = http.get("offerup", url)
            if response["status"] != 200:
                raise SourceError(f"HTTP {response['status']} for {url}")
            rows = parse_offerup(response["body"], url)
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
