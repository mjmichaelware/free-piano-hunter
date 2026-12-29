"""Polite HTTP client with per-source rate limiting. Uses the standard library only."""

from __future__ import annotations

import json
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from free_piano_hunter import __version__
from free_piano_hunter.errors import Blocked, SourceError

USER_AGENT = f"FreePianoHunter/{__version__} (+https://github.com/mjmichaelware/free-piano-hunter)"
MAX_BYTES = 10_000_000


class HTTP:
    def __init__(self, rate_limit_seconds: float = 1.15, timeout: float = 25.0):
        self.rate_limit_seconds = rate_limit_seconds
        self.timeout = timeout
        self.last = 0.0
        self.blocked: set[str] = set()

    def _wait(self) -> None:
        wait = self.rate_limit_seconds - (time.monotonic() - self.last)
        if wait > 0:
            time.sleep(wait)

    def request(
        self,
        source: str,
        url: str,
        *,
        method: str = "GET",
        headers: dict[str, str] | None = None,
        data: bytes | None = None,
        binary_path: Path | None = None,
        attempts: int | None = None,
    ) -> dict[str, Any]:
        if source in self.blocked:
            raise Blocked(f"{source} skipped after persistent access denial or rate limiting")
        tries = attempts if attempts is not None else (2 if source == "craigslist" else 1)
        error = "unknown error"
        hdrs = {"User-Agent": USER_AGENT, "Accept": "*/*"}
        if headers:
            hdrs.update(headers)
        for attempt in range(tries):
            self._wait()
            req = urllib.request.Request(url, data=data, headers=hdrs, method=method)
            code = 0
            effective = url
            ctype = ""
            body = b""
            err_text = ""
            try:
                with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                    code = getattr(resp, "status", 200) or 200
                    effective = resp.geturl() or url
                    ctype = resp.headers.get("Content-Type", "")
                    body = resp.read(MAX_BYTES + 1)
                    if len(body) > MAX_BYTES:
                        raise SourceError(f"Response larger than {MAX_BYTES} bytes: {url}")
            except urllib.error.HTTPError as exc:
                code = exc.code
                effective = exc.geturl() if hasattr(exc, "geturl") else url
                ctype = exc.headers.get("Content-Type", "") if exc.headers else ""
                try:
                    body = exc.read(MAX_BYTES)
                except Exception:
                    body = b""
                err_text = str(exc.reason or exc)
            except urllib.error.URLError as exc:
                err_text = str(exc.reason or exc)
                code = 0
            except TimeoutError:
                err_text = "timeout"
                code = 0
            finally:
                self.last = time.monotonic()

            if code in (404, 410) and binary_path is None:
                return {"status": code, "url": effective, "body": "", "headers": {"content-type": ctype}}
            if 200 <= code < 300:
                if binary_path is not None:
                    if not ctype.startswith("image/") or not body:
                        raise SourceError(f"Expected image, got {ctype or 'unknown content'}: {url}")
                    binary_path.parent.mkdir(parents=True, exist_ok=True)
                    binary_path.write_bytes(body)
                    return {"status": code, "url": effective}
                return {
                    "status": code,
                    "url": effective,
                    "body": body.decode("utf-8", "replace"),
                    "raw": body,
                    "headers": {"content-type": ctype},
                }
            error = f"HTTP {code}" + (f" ({err_text})" if err_text else "") + f" for {url}"
            if code == 429:
                self.blocked.add(source)
                raise Blocked(error + "; source stopped due to rate limiting")
            if code == 403:
                if attempt + 1 == tries:
                    self.blocked.add(source)
                    raise Blocked(error + "; source stopped")
            elif code and code < 500 and code != 408:
                raise SourceError(error)
            if attempt + 1 < tries:
                time.sleep(2)
        raise SourceError(error)

    def get(self, source: str, url: str, **kwargs: Any) -> dict[str, Any]:
        return self.request(source, url, method="GET", **kwargs)

    def post_json(self, source: str, url: str, payload: Any, headers: dict[str, str] | None = None) -> dict[str, Any]:
        data = json.dumps(payload).encode("utf-8")
        hdrs = {"Content-Type": "application/json"}
        if headers:
            hdrs.update(headers)
        return self.request(source, url, method="POST", headers=hdrs, data=data, attempts=1)

    def post_form(self, source: str, url: str, payload: dict[str, str], headers: dict[str, str] | None = None) -> dict[str, Any]:
        from urllib.parse import urlencode

        data = urlencode(payload).encode("utf-8")
        hdrs = {"Content-Type": "application/x-www-form-urlencoded"}
        if headers:
            hdrs.update(headers)
        return self.request(source, url, method="POST", headers=hdrs, data=data, attempts=1)


def host_of(url: str) -> str:
    return urlparse(url).netloc
