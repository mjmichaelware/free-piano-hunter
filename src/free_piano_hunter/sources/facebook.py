"""Optional Facebook Marketplace probe.

Marketplace typically redirects unauthenticated clients to login. This module
reports that state. It does not log in, bypass checkpoints, or scrape cookies.
"""

from __future__ import annotations

from typing import Any
from urllib.parse import quote_plus

from free_piano_hunter.config import AppConfig
from free_piano_hunter.errors import Blocked, Unavailable
from free_piano_hunter.http import HTTP


def marketplace_url(cfg: AppConfig) -> str:
    city = cfg.location.facebook_marketplace_city.strip()
    query = quote_plus("piano")
    if city:
        return f"https://www.facebook.com/marketplace/{city}/search?query={query}&maxPrice=1"
    return f"https://www.facebook.com/marketplace/search?query={query}&maxPrice=1"


def check_facebook(http: HTTP, cfg: AppConfig) -> list[dict[str, Any]]:
    url = marketplace_url(cfg)
    try:
        response = http.get("facebook", url)
    except Blocked as exc:
        raise Unavailable(
            "Facebook Marketplace blocked this request. Use a browser, a saved-search "
            f"alert email, or a JSON export. Details: {exc}"
        ) from exc
    final = (response.get("url") or "").lower()
    if "/login" in final or "checkpoint" in final:
        raise Unavailable(
            "Facebook redirected to login. Marketplace needs a signed-in browser. "
            "Forward a saved-search alert email or drop listings into a JSON file instead."
        )
    raise Unavailable(
        f"Facebook does not provide a verified unattended public feed (HTTP {response['status']}). "
        "Check Marketplace in a browser, or ingest alert emails / JSON."
    )
