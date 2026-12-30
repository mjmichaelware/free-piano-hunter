"""Optional Nextdoor public marketplace pages.

Logged-out pages show a limited selection of listings with city-level locations
and usually no dates. This module reads those public pages only. It does not
log in, reuse cookies, or bypass checkpoints.
"""

from __future__ import annotations

import re
from typing import Any

from bs4 import BeautifulSoup

from free_piano_hunter.config import AppConfig
from free_piano_hunter.errors import SourceError, Unavailable
from free_piano_hunter.http import HTTP
from free_piano_hunter.sources.htmlutil import clean, listing, numeric, require_slug, says_free

LISTING_HREF = re.compile(r"/for_sale_and_free/([0-9a-fA-F-]{8,})")


def nextdoor_urls(city_slug: str) -> list[str]:
    city = require_slug(city_slug, "location.nextdoor_city or location.city_slug")
    return [
        f"https://nextdoor.com/marketplace/{city}/free/musical-instruments/",
        f"https://nextdoor.com/marketplace/{city}/free/",
    ]


def parse_nextdoor(body: str, url: str) -> list[dict[str, Any]]:
    soup = BeautifulSoup(body, "html.parser")
    text = soup.get_text(" ", strip=True).lower()
    if "log in" in text and "for_sale_and_free" not in body and "marketplace" not in text:
        raise Unavailable("Nextdoor requires login for this page. Open Marketplace in a browser.")
    anchors = [a for a in soup.find_all("a", href=True) if LISTING_HREF.search(a["href"])]
    if not anchors:
        if "marketplace" in text or "free" in text:
            return []
        raise SourceError("Nextdoor public listings could not be parsed: " + url)
    rows: list[dict[str, Any]] = []
    parsed_any = False
    for anchor in anchors:
        match = LISTING_HREF.search(anchor["href"])
        if not match:
            continue
        spans = [clean(span.get_text("", strip=False)) for span in anchor.find_all("span")]
        spans = [span for span in spans if span]
        idx = next((i for i, span in enumerate(spans) if span.startswith("·")), None)
        if idx is None or idx < 2:
            continue
        parsed_any = True
        item_title, price_text = spans[0], spans[idx - 1]
        location = spans[idx].lstrip("·").strip()
        item = listing(
            "nextdoor",
            match.group(1),
            item_title,
            numeric(price_text),
            location,
            "https://nextdoor.com/for_sale_and_free/" + match.group(1) + "/",
        )
        sold = bool(re.search(r"sold|pending", price_text, re.I))
        item["free_confirmed"] = item["price"] == 0 and not sold
        item["_potential"] = (not sold) and (
            item["price"] in (0, 1) or (item["price"] is None and says_free(item_title))
        )
        if item["price"] == 1:
            item["free_confirmed"] = says_free(item_title)
        item["image_urls"] = [img["src"] for img in anchor.select("img[src]")][:2]
        rows.append(item)
    if anchors and not parsed_any:
        raise SourceError("Nextdoor listing format changed: " + url)
    return rows


def collect_nextdoor(http: HTTP, cfg: AppConfig) -> tuple[dict[str, dict[str, Any]], dict[str, Any]]:
    city = cfg.location.nextdoor_city or cfg.location.city_slug
    urls = nextdoor_urls(city)
    status: dict[str, Any] = {"status": "ok", "errors": [], "searches": []}
    found: dict[str, dict[str, Any]] = {}
    success = 0
    for url in urls:
        if "nextdoor" in http.blocked:
            break
        try:
            response = http.get("nextdoor", url)
            final = (response.get("url") or "").lower()
            if "/login" in final or "checkpoint" in final:
                raise Unavailable("Nextdoor redirected to login. Open Marketplace in a browser.")
            if response["status"] != 200:
                raise SourceError(f"HTTP {response['status']} for {url}")
            rows = parse_nextdoor(response["body"], url)
            success += 1
            status["searches"].append({"url": url, "results": len(rows)})
            for row in rows:
                found.setdefault(row["key"], row)
        except Unavailable:
            raise
        except Exception as exc:
            status["errors"].append(str(exc))
    if status["errors"]:
        status["status"] = "partial" if success else "failed"
    status["results"] = len(found)
    return found, status
