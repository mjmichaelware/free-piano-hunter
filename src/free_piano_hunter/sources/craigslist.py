"""Craigslist public search JSON client, with local distance filtering."""

from __future__ import annotations

import html
import json
import re
from datetime import datetime
from typing import Any
from urllib.parse import urlencode

from bs4 import BeautifulSoup

from free_piano_hunter.config import AppConfig
from free_piano_hunter.errors import Blocked, SourceError
from free_piano_hunter.geo import haversine_miles
from free_piano_hunter.http import HTTP
from free_piano_hunter.timeutil import age_label, parse_time, zone

API = "https://sapi.craigslist.org/web/v8/postings/search/full"

RELEVANT = re.compile(
    r"piano|keyboard|key\s*board|yamaha|casio|roland|korg|kawai|clavinova|privia|"
    r"alesis|donner|weighted|hammer|\bgha\b|\b88\b|synth|synthesi[sz]er|\bmidi\b|"
    r"musical|instrument|\borgan\b|kurzweil|nord\b",
    re.I,
)


def search_url(
    category: str,
    postal: str,
    query: str | None = None,
    radius: float = 5,
    sort: str = "date",
    max_price: int | None = None,
    offset: int = 0,
) -> str:
    params: dict[str, str] = {"searchPath": category}
    if query:
        params["query"] = query
    params.update(
        {
            "sort": sort,
            "batch": f"1-{offset}-360-1-0",
            "lang": "en",
            "cc": "us",
            "postal": postal,
            "search_distance": str(int(radius) if float(radius).is_integer() else radius),
        }
    )
    if max_price is not None:
        params["max_price"] = str(max_price)
    return API + "?" + urlencode(params)


def _distance(cfg: AppConfig, lat: float, lon: float) -> float | None:
    if not cfg.location.has_coordinates:
        return None
    return haversine_miles(cfg.location.lat, cfg.location.lon, lat, lon)


def decode(payload: dict[str, Any], category: str, cfg: AppConfig) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    if not isinstance(payload, dict) or not isinstance(payload.get("data"), dict):
        raise SourceError("Craigslist response has no data object")
    if payload.get("errors"):
        raise SourceError("Craigslist errors: " + json.dumps(payload["errors"])[:500])
    data = payload["data"]
    loc = data.get("location") or {}
    site = cfg.location.craigslist_site
    market_url = str(loc.get("url") or "")
    if site and market_url and site not in market_url:
        raise SourceError(f"Unexpected Craigslist market: {loc!r} (wanted {site})")
    params = {
        p.get("key"): str(p.get("value"))
        for p in data.get("humanReadableParams", [])
        if isinstance(p, dict)
    }
    if params.get("postal") and params.get("postal") != cfg.location.zip:
        raise SourceError(f"Craigslist did not confirm postal code {cfg.location.zip}: {params!r}")
    if data.get("categoryAbbr") and data["categoryAbbr"] != category:
        raise SourceError(f"Unexpected Craigslist category: {data.get('categoryAbbr')} (wanted {category})")
    items = data.get("items")
    if not isinstance(items, list):
        raise SourceError("Craigslist response has no items array")
    decode_tbl = data.get("decode") or {}
    if not items:
        return [], data
    if not isinstance(decode_tbl, dict) or "minPostingId" not in decode_tbl or "minPostedDate" not in decode_tbl:
        raise SourceError("Craigslist decoding information is missing")
    tz_name = cfg.location.timezone
    out: list[dict[str, Any]] = []
    for it in items:
        try:
            if not isinstance(it, list) or len(it) < 6:
                raise ValueError("unexpected item structure")
            tags: dict[Any, list[Any]] = {}
            for extra in it[5:]:
                if isinstance(extra, list) and extra:
                    tags[extra[0]] = extra[1:]
            title = next((x for x in reversed(it[5:]) if isinstance(x, str)), None)
            slug = (tags.get(6) or [""])[0]
            key = (tags.get(13) or [""])[0]
            if not title or not key:
                raise ValueError("missing title or listing key")
            location, lat, lon, dist = None, None, None, None
            rawloc = it[4] if isinstance(it[4], str) else ""
            parts = rawloc.split("~")
            ids = parts[0].split(":")
            try:
                idx = int(ids[1]) if len(ids) > 1 else int(ids[0])
                descriptions = decode_tbl.get("locationDescriptions") or []
                if 0 <= idx < len(descriptions):
                    location = descriptions[idx] or None
            except (IndexError, ValueError, TypeError):
                pass
            if len(parts) >= 3:
                try:
                    lat, lon = float(parts[1]), float(parts[2])
                    dist = _distance(cfg, lat, lon)
                except ValueError:
                    pass
            raw_price = it[3] if len(it) > 3 else None
            label = (tags.get(10) or [None])[0]
            if category == "zip" or (isinstance(label, str) and label.strip().lower() == "free"):
                price, free = 0, True
            elif isinstance(raw_price, (int, float)) and raw_price >= 0:
                price, free = raw_price, raw_price == 0
            else:
                price, free = None, False
            ts = datetime.fromtimestamp(decode_tbl["minPostedDate"] + it[1], zone(tz_name)).isoformat(timespec="seconds")
            images = []
            for im in tags.get(4, [])[:2]:
                if isinstance(im, str) and ":" in im:
                    images.append("https://images.craigslist.org/" + im.split(":", 1)[1] + "_600x450.jpg")
            listing_id = str(decode_tbl["minPostingId"] + it[0])
            listing_url = (
                f"https://www.craigslist.org/view/d/{slug}/{key}"
                if slug
                else f"https://www.craigslist.org/view/d/{key}"
            )
            out.append(
                {
                    "source": "craigslist",
                    "id": listing_id,
                    "key": "craigslist:" + listing_id,
                    "title": title,
                    "price": price,
                    "price_label": label,
                    "free_confirmed": free,
                    "location": location,
                    "lat": lat,
                    "lon": lon,
                    "distance_miles": dist,
                    "posted": ts,
                    "posted_basis": "Craigslist search timestamp; may reflect a later update",
                    "age": age_label(ts, tz_name),
                    "url": listing_url,
                    "category": category,
                    "image_urls": images,
                    "market": market_url,
                }
            )
        except Exception as exc:
            raise SourceError(f"Could not decode Craigslist item ({exc}); the response format may have changed") from exc
    return out, data


def craigslist_search(
    http: HTTP,
    cfg: AppConfig,
    category: str,
    query: str | None,
    radius: float = 5,
    sort: str = "date",
    max_price: int | None = None,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    url = search_url(category, cfg.location.zip, query, radius, sort, max_price)
    headers = {}
    if cfg.location.craigslist_site:
        headers["Referer"] = f"https://{cfg.location.craigslist_site}.craigslist.org/"
    else:
        headers["Referer"] = "https://www.craigslist.org/"
    response = http.get("craigslist", url, headers=headers)
    if response["status"] != 200:
        raise SourceError(f"HTTP {response['status']} for {url}")
    try:
        payload = json.loads(response["body"])
    except ValueError as exc:
        raise SourceError(f"Invalid JSON from Craigslist: {url}") from exc
    rows, data = decode(payload, category, cfg)
    return rows, {
        "url": url,
        "results": len(rows),
        "actual_radius_miles": (data.get("location") or {}).get("radius"),
        "humanReadableParams": data.get("humanReadableParams", []),
        "market": (data.get("location") or {}).get("url"),
    }


def fetch_detail(http: HTTP, cfg: AppConfig, item: dict[str, Any], download_dir=None) -> None:
    headers = {"Referer": "https://www.craigslist.org/"}
    response = http.get("craigslist", item["url"], headers=headers)
    if response["status"] in (404, 410):
        item["detail_status"] = "unavailable"
        return
    soup = BeautifulSoup(response["body"], "html.parser")
    product = None
    for script in soup.find_all("script", type="application/ld+json"):
        try:
            obj = json.loads(script.string or script.get_text() or "")
            if isinstance(obj, dict) and obj.get("@type") == "Product":
                product = obj
        except ValueError:
            continue
    body = soup.select_one("#postingbody")
    tz_name = cfg.location.timezone
    if body is not None:
        for unwanted in body.select(".print-information"):
            unwanted.decompose()
        description = body.get_text("\n", strip=True)
    elif product:
        description = html.unescape(product.get("description") or "")
    else:
        text = soup.get_text(" ", strip=True).lower()
        if any(flag in text for flag in ("this posting has been deleted", "this posting has expired", "this posting has been removed")):
            item["detail_status"] = "unavailable"
            return
        raise SourceError("Could not find listing description: " + item["url"])
    item["description"] = description
    item["attributes"] = [a.get_text(" ", strip=True) for a in soup.select(".attrgroup span, .attrgroup .attr")]
    for info in soup.select(".postinginfo"):
        stamp = info.find("time")
        if not stamp:
            continue
        parsed = parse_time(stamp.get("datetime"), tz_name)
        label = info.get_text(" ", strip=True).lower()
        if parsed and label.startswith("posted:"):
            item["posted"] = parsed.isoformat(timespec="seconds")
            item["posted_basis"] = "Original posting time from listing page"
            item["age"] = age_label(item["posted"], tz_name)
        elif parsed and label.startswith("updated:"):
            item["updated"] = parsed.isoformat(timespec="seconds")
    offer = (product or {}).get("offers") or {}
    if isinstance(offer, dict):
        place = offer.get("availableAtOrFrom") or {}
        if isinstance(place, dict):
            geo = place.get("geo") or {}
            if geo.get("latitude") and geo.get("longitude"):
                try:
                    lat, lon = float(geo["latitude"]), float(geo["longitude"])
                    item["lat"], item["lon"] = lat, lon
                    item["distance_miles"] = _distance(cfg, lat, lon)
                except (TypeError, ValueError):
                    pass
            addr = place.get("address") or {}
            if not item.get("location") and addr.get("addressLocality"):
                item["location"] = addr["addressLocality"]
        if item.get("category") != "zip" and offer.get("price") is not None:
            try:
                detail_price = float(offer["price"])
                item["price"] = int(detail_price) if detail_price.is_integer() else detail_price
            except (ValueError, TypeError):
                pass
    text = (item.get("title") or "") + "\n" + description
    cleaned = re.sub(r"\bfree\s+(?:home\s+)?(?:delivery|shipping|tuning|lessons?)\b", "", text, flags=re.I)
    says_free = bool(re.search(r"\bfree\b|\bgiving\s+(?:it\s+)?away\b|\bgiveaway\b", cleaned, re.I))
    if item.get("category") == "zip" or item.get("price") == 0:
        item["free_confirmed"] = True
    elif item.get("price") in (1, None):
        item["free_confirmed"] = says_free
    else:
        item["free_confirmed"] = False
    if product and isinstance(product.get("image"), list) and product["image"]:
        item["image_urls"] = product["image"][:2]
    item["detail_status"] = "ok"
    if download_dir:
        item["photos"] = []
        item["photo_errors"] = []
        for n, url in enumerate(item.get("image_urls") or [], 1):
            if not isinstance(url, str) or not url.startswith("https://images.craigslist.org/"):
                continue
            if n > 2:
                break
            path = download_dir / f"craigslist-{item['id']}-{n}.jpg"
            try:
                http.get("craigslist", url, binary_path=path)
                item["photos"].append(str(path))
            except SourceError as exc:
                item["photo_errors"].append(str(exc))
                if isinstance(exc, Blocked):
                    raise


def split_terms(terms: list[str]) -> list[str]:
    """Return the configured search terms as separate Craigslist queries.

    Craigslist stops returning results when many terms are joined with "|":
    the full list of ~28 terms returns 0 listings, while "piano" alone returns
    dozens. Searching one term at a time and merging by posting id avoids that.
    Any "|" already inside a configured term is split as well.
    """
    out: list[str] = []
    seen: set[str] = set()
    for term in terms:
        for piece in str(term).split("|"):
            piece = " ".join(piece.split())
            if piece and piece.lower() not in seen:
                seen.add(piece.lower())
                out.append(piece)
    return out


def collect_craigslist(
    http: HTTP,
    cfg: AppConfig,
    *,
    near_misses: bool = False,
    include_wider: bool = False,
) -> tuple[dict[str, dict[str, Any]], dict[str, Any]]:
    queries: list[str | None] = list(split_terms(cfg.terms))
    radius = cfg.location.radius_miles
    wider = float((cfg.raw.get("search") or {}).get("wider_radius_miles") or 50)
    searches: list[tuple[str, str | None, float, str, int | None]] = []
    if near_misses:
        searches.append(("msa", "digital piano", radius, "priceasc", None))
        for q in split_terms(["digital", "weighted", "88", "clavinova", "privia", "hammer"]):
            searches.append(("msa", q, wider, "priceasc", 1200))
        for q in split_terms(
            ["digital piano", "electric piano", "electronic piano", "weighted keys", "hammer action", "clavinova", "privia"]
        ):
            searches.append(("sss", q, min(wider, 15), "priceasc", 700))
        for q in queries:
            searches.append(("zip", q, wider, "date", None))
            searches.append(("msa", q, wider, "date", 1))
            searches.append(("sss", q, wider, "date", 1))
    else:
        for q in queries:
            searches.append(("zip", q, radius, "date", None))
            searches.append(("msa", q, radius, "date", 1))
            searches.append(("sss", q, radius, "date", 1))
        # Also scan every nearby free listing and keep music-related titles,
        # so a free piano whose title uses none of the terms is still caught.
        searches.append(("zip", None, radius, "date", None))
        if include_wider:
            for q in queries:
                searches.append(("zip", q, wider, "date", None))

    status: dict[str, Any] = {"status": "ok", "errors": [], "searches": [], "queries": len(queries)}
    collected: dict[str, dict[str, Any]] = {}
    raw_ids: set[str] = set()
    succeeded = 0
    for category, q, search_radius, sort, max_price in searches:
        if "craigslist" in http.blocked:
            break
        try:
            rows, info = craigslist_search(http, cfg, category, q, search_radius, sort, max_price)
            info["tag"] = category
            info["query"] = q
            status["searches"].append(info)
            succeeded += 1
            actual = info.get("actual_radius_miles")
            if actual is not None and float(actual) != float(search_radius):
                warning = (
                    f"Requested {search_radius} miles; Craigslist used {actual}. Coordinates are filtered locally."
                )
                if warning not in status.setdefault("warnings", []):
                    status["warnings"].append(warning)
            if max_price is not None:
                readable = {p.get("key"): str(p.get("value")) for p in info["humanReadableParams"] if isinstance(p, dict)}
                if "max_price" in readable and readable.get("max_price") != str(max_price):
                    raise SourceError(f"Craigslist did not confirm max_price={max_price} for {category}")
            for row in rows:
                raw_ids.add(row["key"])
                row["_wide"] = bool(near_misses or search_radius > radius)
                if q is None and not RELEVANT.search(row["title"]):
                    continue
                old = collected.get(row["key"])
                if old is None or (old.get("_wide") and not row["_wide"]):
                    collected[row["key"]] = row
        except Exception as exc:
            status["errors"].append(str(exc))
    status["unique_results"] = len(raw_ids)
    if status["errors"]:
        status["status"] = "partial" if succeeded else "failed"
    return collected, status
