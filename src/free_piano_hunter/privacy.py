"""Redact location and alert secrets from public logs."""

from __future__ import annotations

import os
from typing import Any

from free_piano_hunter.config import AppConfig

REDACTED = "[redacted]"


def public_log_enabled(explicit: bool = False) -> bool:
    if explicit:
        return True
    flag = (os.environ.get("FPH_PUBLIC_LOG") or "").strip().lower()
    if flag in {"1", "true", "yes", "on"}:
        return True
    return os.environ.get("GITHUB_ACTIONS") == "true"


def _add_secret(values: list[str], raw: Any) -> None:
    if raw is None:
        return
    text = str(raw).strip()
    if not text or text in {"0", "0.0", "YOUR_ZIP"}:
        return
    if text not in values:
        values.append(text)


def secret_values(cfg: AppConfig | None = None) -> list[str]:
    values: list[str] = []
    for name in (
        "FPH_ZIP",
        "FPH_LAT",
        "FPH_LON",
        "FPH_NTFY_TOPIC",
        "NTFY_TOPIC",
        "FPH_NTFY_TOKEN",
        "FPH_STATE_KEY",
    ):
        _add_secret(values, os.environ.get(name))
    if cfg is not None:
        _add_secret(values, cfg.location.zip)
        _add_secret(values, cfg.location.lat)
        _add_secret(values, cfg.location.lon)
        ntfy = (cfg.section("alerts").get("ntfy") or {})
        _add_secret(values, ntfy.get("topic"))
        _add_secret(values, ntfy.get("token"))
    values.sort(key=len, reverse=True)
    return values


def redact_text(text: str, secrets: list[str] | None = None, cfg: AppConfig | None = None) -> str:
    out = text
    for secret in secrets if secrets is not None else secret_values(cfg):
        if secret:
            out = out.replace(secret, REDACTED)
    return out


def redact_obj(obj: Any, secrets: list[str] | None = None, cfg: AppConfig | None = None) -> Any:
    secrets = secrets if secrets is not None else secret_values(cfg)
    if isinstance(obj, dict):
        redacted = {}
        for key, value in obj.items():
            if key in {"center", "zip", "lat", "lon", "topic", "postal"}:
                redacted[key] = REDACTED
            elif key in {"distance_miles"}:
                redacted[key] = None
            else:
                redacted[key] = redact_obj(value, secrets, cfg)
        return redacted
    if isinstance(obj, list):
        return [redact_obj(item, secrets, cfg) for item in obj]
    if isinstance(obj, str):
        return redact_text(obj, secrets, cfg)
    if isinstance(obj, float):
        as_text = str(obj)
        if as_text in secrets:
            return REDACTED
    return obj


def public_scan_result(result: dict[str, Any], cfg: AppConfig) -> dict[str, Any]:
    redacted = redact_obj(result, cfg=cfg)
    if isinstance(redacted, dict):
        redacted.pop("center", None)
        redacted["location"] = REDACTED
    return redacted
