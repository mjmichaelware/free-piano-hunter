"""Optional alert channels. Each stays off unless configured."""

from __future__ import annotations

from typing import Any

from free_piano_hunter.config import AppConfig
from free_piano_hunter.http import HTTP
from free_piano_hunter.notify.channels import send_all


def notify_matches(http: HTTP, cfg: AppConfig, items: list[dict[str, Any]]) -> list[dict[str, Any]]:
    results = []
    for item in items:
        results.append({"key": item.get("key"), "channels": send_all(http, cfg, item)})
    return results
