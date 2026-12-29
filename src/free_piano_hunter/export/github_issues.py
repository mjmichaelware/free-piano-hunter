"""Create a GitHub issue for a match when configured."""

from __future__ import annotations

from typing import Any

from free_piano_hunter.config import AppConfig
from free_piano_hunter.http import HTTP
from free_piano_hunter.notify.channels import alert_body, alert_title


def create_issue(http: HTTP, cfg: AppConfig, item: dict[str, Any]) -> str:
    github = cfg.section("github")
    if not github.get("issues_enabled"):
        return "skipped"
    repo = github.get("repo") or ""
    token = github.get("token") or ""
    if not repo or not token:
        return "skipped: missing repo or token"
    url = f"https://api.github.com/repos/{repo}/issues"
    payload = {
        "title": alert_title(item),
        "body": alert_body(item) + f"\n\nListing key: `{item.get('key')}`",
        "labels": ["piano-match"],
    }
    http.post_json(
        "github",
        url,
        payload,
        headers={
            "Authorization": f"Bearer {token}",
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
        },
    )
    return "created"
