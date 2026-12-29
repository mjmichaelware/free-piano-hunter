"""Parse forwarded saved-search alert emails (.eml or raw text)."""

from __future__ import annotations

import email
import hashlib
import re
from email import policy
from pathlib import Path
from typing import Any

from free_piano_hunter.errors import SourceError

URL_RE = re.compile(r"https?://[^\s\"'<>]+", re.I)
CRAIGSLIST_RE = re.compile(
    r"https?://(?:[a-z]+\.)?craigslist\.org/[^\s\"'<>]+|/view/d/[^\s\"'<>]+",
    re.I,
)
KSL_RE = re.compile(r"https?://classifieds\.ksl\.com/listing/\d+", re.I)
FACEBOOK_RE = re.compile(r"https?://(?:www\.)?facebook\.com/marketplace/item/\d+", re.I)
ID_RE = re.compile(r"(\d{8,})")


def _message_text(raw: bytes | str) -> tuple[str, str]:
    if isinstance(raw, str):
        raw_bytes = raw.encode("utf-8", "replace")
    else:
        raw_bytes = raw
    try:
        msg = email.message_from_bytes(raw_bytes, policy=policy.default)
    except Exception as exc:
        raise SourceError(f"Could not parse email: {exc}") from exc
    subject = str(msg.get("subject") or "")
    chunks: list[str] = [subject]
    if msg.is_multipart():
        for part in msg.walk():
            ctype = part.get_content_type()
            if ctype in {"text/plain", "text/html"}:
                try:
                    chunks.append(part.get_content())
                except Exception:
                    payload = part.get_payload(decode=True) or b""
                    chunks.append(payload.decode("utf-8", "replace"))
    else:
        try:
            chunks.append(msg.get_content())
        except Exception:
            payload = msg.get_payload(decode=True) or b""
            chunks.append(payload.decode("utf-8", "replace") if isinstance(payload, bytes) else str(payload))
    return subject, "\n".join(str(c) for c in chunks)


def _source_for(url: str) -> str:
    lowered = url.lower()
    if "craigslist.org" in lowered:
        return "craigslist"
    if "ksl.com" in lowered:
        return "ksl"
    if "facebook.com" in lowered:
        return "facebook"
    return "email"


def listings_from_text(text: str, subject: str = "") -> list[dict[str, Any]]:
    urls = []
    for match in URL_RE.findall(text):
        url = match.rstrip(").,]>")
        if any(token in url.lower() for token in ("craigslist.org", "ksl.com/listing", "facebook.com/marketplace/item")):
            urls.append(url)
    # Preserve order, drop duplicates.
    seen: set[str] = set()
    unique = []
    for url in urls:
        if url not in seen:
            seen.add(url)
            unique.append(url)
    listings = []
    for url in unique:
        source = _source_for(url)
        id_match = ID_RE.search(url)
        listing_id = id_match.group(1) if id_match else hashlib.sha1(url.encode()).hexdigest()[:12]
        title = subject or f"{source} alert listing"
        # Prefer a nearby line that looks like a title.
        for line in text.splitlines():
            if url in line:
                cleaned = URL_RE.sub("", line).strip(" -|\t")
                if cleaned:
                    title = cleaned[:200]
                break
        listings.append(
            {
                "source": source,
                "id": listing_id,
                "key": f"{source}:{listing_id}",
                "title": title,
                "description": text[:4000],
                "price": 0 if re.search(r"\bfree\b|\$0\b", text, re.I) else None,
                "free_confirmed": bool(re.search(r"\bfree\b|\$0\b", text, re.I)),
                "url": url,
                "category": "email",
                "image_urls": [],
                "distance_miles": None,
            }
        )
    return listings


def load_email_dir(directory: str | Path) -> list[dict[str, Any]]:
    root = Path(directory).expanduser()
    if not root.exists():
        raise SourceError(f"Email directory not found: {root}")
    files = sorted(
        [p for p in root.iterdir() if p.is_file() and p.suffix.lower() in {".eml", ".txt", ".html", ".htm"}]
    )
    listings: list[dict[str, Any]] = []
    seen: set[str] = set()
    for path in files:
        raw = path.read_bytes()
        if path.suffix.lower() == ".eml":
            subject, text = _message_text(raw)
        else:
            subject, text = path.stem, raw.decode("utf-8", "replace")
        for item in listings_from_text(text, subject=subject):
            if item["key"] not in seen:
                seen.add(item["key"])
                listings.append(item)
    return listings
