"""Alert delivery for ntfy, Pushover, Telegram, Discord, Slack, webhooks, SMTP, and Termux."""

from __future__ import annotations

import json
import shutil
import smtplib
import subprocess
from email.message import EmailMessage
from typing import Any
from urllib.parse import quote

from free_piano_hunter.config import AppConfig
from free_piano_hunter.http import HTTP


def alert_title(item: dict[str, Any]) -> str:
    model = item.get("matched_model")
    title = item.get("title") or "Piano listing"
    prefix = "Free piano match"
    if item.get("status") == "possible":
        prefix = "Possible free piano"
    if model:
        return f"{prefix}: {model}"
    return f"{prefix}: {title[:80]}"


def alert_body(item: dict[str, Any]) -> str:
    bits = [
        item.get("title") or "",
        f"Status: {item.get('status')} (score {item.get('score')})",
    ]
    if item.get("matched_model"):
        bits.append(f"Model: {item['matched_model']}")
    classification = item.get("classification") or {}
    if classification.get("keys"):
        bits.append(f"Keys: {classification['keys']}")
    if classification.get("action"):
        bits.append(f"Action: {classification['action']}")
    if item.get("distance_miles") is not None:
        bits.append(f"Distance: {item['distance_miles']} miles")
    if item.get("location"):
        bits.append(f"Location: {item['location']}")
    if item.get("url"):
        bits.append(item["url"])
    if item.get("review_hint"):
        bits.append(item["review_hint"])
    return "\n".join(b for b in bits if b)


def photo_url(item: dict[str, Any]) -> str | None:
    urls = item.get("image_urls") or []
    for url in urls:
        if isinstance(url, str) and url.startswith("http"):
            return url
    return None


def send_ntfy(http: HTTP, cfg: AppConfig, item: dict[str, Any]) -> str:
    ntfy = (cfg.section("alerts").get("ntfy") or {})
    if not ntfy.get("enabled") or not ntfy.get("topic"):
        return "skipped"
    server = str(ntfy.get("server") or "https://ntfy.sh").rstrip("/")
    topic = str(ntfy["topic"])
    headers = {
        "Title": alert_title(item),
        "Priority": str(ntfy.get("priority") or "high"),
        "Tags": "musical_keyboard",
    }
    if item.get("url"):
        headers["Click"] = item["url"]
        headers["Actions"] = f"view, Open listing, {item['url']}"
    photo = photo_url(item)
    if photo:
        headers["Attach"] = photo
    token = ntfy.get("token")
    if token:
        headers["Authorization"] = f"Bearer {token}"
    http.request(
        "ntfy",
        f"{server}/{quote(topic)}",
        method="POST",
        headers=headers,
        data=alert_body(item).encode("utf-8"),
        attempts=1,
    )
    return "sent"


def send_pushover(http: HTTP, cfg: AppConfig, item: dict[str, Any]) -> str:
    pushover = cfg.section("alerts").get("pushover") or {}
    if not pushover.get("enabled") or not pushover.get("token") or not pushover.get("user"):
        return "skipped"
    payload = {
        "token": pushover["token"],
        "user": pushover["user"],
        "title": alert_title(item),
        "message": alert_body(item),
        "priority": "1",
    }
    if item.get("url"):
        payload["url"] = item["url"]
        payload["url_title"] = "Open listing"
    http.post_form("pushover", "https://api.pushover.net/1/messages.json", payload)
    return "sent"


def send_telegram(http: HTTP, cfg: AppConfig, item: dict[str, Any]) -> str:
    telegram = cfg.section("alerts").get("telegram") or {}
    if not telegram.get("enabled") or not telegram.get("bot_token") or not telegram.get("chat_id"):
        return "skipped"
    token = telegram["bot_token"]
    photo = photo_url(item)
    text = f"{alert_title(item)}\n\n{alert_body(item)}"
    if photo:
        http.post_json(
            "telegram",
            f"https://api.telegram.org/bot{token}/sendPhoto",
            {"chat_id": telegram["chat_id"], "photo": photo, "caption": text[:1024]},
        )
    else:
        http.post_json(
            "telegram",
            f"https://api.telegram.org/bot{token}/sendMessage",
            {"chat_id": telegram["chat_id"], "text": text, "disable_web_page_preview": False},
        )
    return "sent"


def send_discord(http: HTTP, cfg: AppConfig, item: dict[str, Any]) -> str:
    discord = cfg.section("alerts").get("discord") or {}
    if not discord.get("enabled") or not discord.get("webhook_url"):
        return "skipped"
    embed: dict[str, Any] = {
        "title": alert_title(item),
        "description": alert_body(item),
        "url": item.get("url") or None,
    }
    photo = photo_url(item)
    if photo:
        embed["image"] = {"url": photo}
    http.post_json("discord", discord["webhook_url"], {"embeds": [embed]})
    return "sent"


def send_slack(http: HTTP, cfg: AppConfig, item: dict[str, Any]) -> str:
    slack = cfg.section("alerts").get("slack") or {}
    if not slack.get("enabled") or not slack.get("webhook_url"):
        return "skipped"
    text = f"*{alert_title(item)}*\n{alert_body(item)}"
    http.post_json("slack", slack["webhook_url"], {"text": text})
    return "sent"


def send_webhook(http: HTTP, cfg: AppConfig, item: dict[str, Any]) -> str:
    webhook = cfg.section("alerts").get("webhook") or {}
    if not webhook.get("enabled") or not webhook.get("url"):
        return "skipped"
    http.post_json("webhook", webhook["url"], {"event": "piano_match", "listing": item})
    return "sent"


def send_smtp(cfg: AppConfig, item: dict[str, Any]) -> str:
    smtp = cfg.section("alerts").get("smtp") or {}
    if not smtp.get("enabled") or not smtp.get("host") or not smtp.get("to_addr"):
        return "skipped"
    msg = EmailMessage()
    msg["Subject"] = alert_title(item)
    msg["From"] = smtp.get("from_addr") or smtp.get("user") or "free-piano-hunter@localhost"
    msg["To"] = smtp["to_addr"]
    msg.set_content(alert_body(item))
    port = int(smtp.get("port") or 587)
    with smtplib.SMTP(smtp["host"], port, timeout=25) as client:
        if smtp.get("starttls", True):
            client.starttls()
        if smtp.get("user"):
            client.login(smtp["user"], smtp.get("password") or "")
        client.send_message(msg)
    return "sent"


def send_termux(item: dict[str, Any]) -> str:
    binary = shutil.which("termux-notification")
    if not binary:
        return "skipped"
    cmd = [
        binary,
        "--title",
        alert_title(item),
        "--content",
        alert_body(item)[:500],
        "--priority",
        "high",
    ]
    if item.get("url"):
        cmd.extend(["--action", f"termux-open-url {item['url']}"])
    subprocess.run(cmd, check=False, timeout=15)
    return "sent"


def send_all(http: HTTP, cfg: AppConfig, item: dict[str, Any]) -> dict[str, str]:
    results: dict[str, str] = {}
    senders = [
        ("ntfy", lambda: send_ntfy(http, cfg, item)),
        ("pushover", lambda: send_pushover(http, cfg, item)),
        ("telegram", lambda: send_telegram(http, cfg, item)),
        ("discord", lambda: send_discord(http, cfg, item)),
        ("slack", lambda: send_slack(http, cfg, item)),
        ("webhook", lambda: send_webhook(http, cfg, item)),
        ("smtp", lambda: send_smtp(cfg, item)),
    ]
    termux_enabled = bool((cfg.section("alerts").get("termux") or {}).get("enabled"))
    if termux_enabled:
        senders.append(("termux", lambda: send_termux(item)))
    for name, fn in senders:
        try:
            results[name] = fn()
        except Exception as exc:
            results[name] = f"error: {exc}"
    return results
