"""Optional KSL Classifieds probe.

KSL often blocks plain HTTP clients. This module performs a single ordinary GET
and reports when the source is unavailable. It does not bypass captchas, log in,
or scrape credentials.
"""

from __future__ import annotations

import re
from typing import Any

from bs4 import BeautifulSoup

from free_piano_hunter.errors import Blocked, SourceError, Unavailable
from free_piano_hunter.http import HTTP

SEARCHES = [
    "https://classifieds.ksl.com/v2/search/cat/FREE/keyword/piano",
    "https://classifieds.ksl.com/v2/search/cat/FREE/keyword/keyboard",
]


def check_ksl(http: HTTP) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for url in SEARCHES:
        try:
            response = http.get("ksl", url)
        except Blocked as exc:
            raise Unavailable(
                "KSL Classifieds blocked this request (HTTP 403 or rate limit). "
                "Open the search pages in a browser, or ingest a JSON export / alert email. "
                f"Details: {exc}"
            ) from exc
        if response["status"] != 200:
            raise Unavailable(f"KSL returned HTTP {response['status']} for {url}")
        soup = BeautifulSoup(response["body"], "html.parser")
        found: dict[str, dict[str, Any]] = {}
        for anchor in soup.find_all("a", href=True):
            match = re.search(r"/listing/(\d+)", anchor["href"])
            if not match:
                continue
            title = anchor.get_text(" ", strip=True)
            if not title:
                img = anchor.find("img", alt=True)
                title = img.get("alt", "").strip() if img else ""
            listing_id = match.group(1)
            if title and listing_id not in found:
                found[listing_id] = {
                    "source": "ksl",
                    "id": listing_id,
                    "key": "ksl:" + listing_id,
                    "title": title,
                    "price": None,
                    "free_confirmed": False,
                    "location": None,
                    "distance_miles": None,
                    "posted": None,
                    "url": "https://classifieds.ksl.com/listing/" + listing_id,
                    "review_hint": "Open listing to verify price, distance, date, and keyboard specifications.",
                }
        if not found:
            raise Unavailable(
                "KSL response contained no parseable listing links. "
                "The site may require a browser. URL: " + url
            )
        rows.extend(found.values())
    return rows
