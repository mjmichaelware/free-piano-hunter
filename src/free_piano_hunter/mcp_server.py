"""Minimal MCP stdio server: scan, list candidates, mark a listing, show status."""

from __future__ import annotations

import json
import sys
from typing import Any

from free_piano_hunter import __version__
from free_piano_hunter.config import load_config
from free_piano_hunter.scan import run_scan
from free_piano_hunter.store import Store
from free_piano_hunter.timeutil import now_iso

PROTOCOL = "2025-06-18"

TOOLS = [
    {
        "name": "scan",
        "description": "Scan configured classifieds sources for free weighted 88-key digital pianos.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "craigslist_only": {"type": "boolean"},
                "near_misses": {"type": "boolean"},
                "include_all": {"type": "boolean"},
                "dry_run": {"type": "boolean"},
            },
        },
    },
    {
        "name": "list_candidates",
        "description": "List stored candidate listings from the local SQLite database.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "status": {"type": "string", "description": "Filter by match, possible, rejected, or near_miss"},
                "limit": {"type": "integer"},
            },
        },
    },
    {
        "name": "mark_listing",
        "description": "Mark a listing as match, possible, rejected, or near_miss.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "key": {"type": "string", "description": "Listing key such as craigslist:123"},
                "status": {"type": "string"},
                "reason": {"type": "string"},
            },
            "required": ["key", "status"],
        },
    },
    {
        "name": "show_status",
        "description": "Show last scan status and database counts.",
        "inputSchema": {"type": "object", "properties": {}},
    },
]


def _ok(id_: Any, result: Any) -> dict[str, Any]:
    return {"jsonrpc": "2.0", "id": id_, "result": result}


def _err(id_: Any, code: int, message: str) -> dict[str, Any]:
    return {"jsonrpc": "2.0", "id": id_, "error": {"code": code, "message": message}}


def _text(payload: Any, is_error: bool = False) -> dict[str, Any]:
    return {"content": [{"type": "text", "text": json.dumps(payload, indent=2, ensure_ascii=False)}], "isError": is_error}


def handle_tool(name: str, arguments: dict[str, Any] | None) -> dict[str, Any]:
    args = arguments or {}
    cfg = load_config(require_location=name == "scan")
    if name == "scan":
        result, _code = run_scan(
            cfg,
            craigslist_only=bool(args.get("craigslist_only")),
            near_misses=bool(args.get("near_misses")),
            include_all=bool(args.get("include_all")),
            dry_run=bool(args.get("dry_run")),
        )
        return _text(result)
    store = Store(cfg.sqlite_path)
    try:
        if name == "list_candidates":
            rows = store.list_listings(status=args.get("status"), limit=int(args.get("limit") or 50))
            return _text(rows)
        if name == "mark_listing":
            key = str(args.get("key") or "")
            status = str(args.get("status") or "")
            if status not in {"match", "possible", "rejected", "near_miss"}:
                return _text({"error": "status must be match, possible, rejected, or near_miss"}, True)
            store.mark(key, status, str(args.get("reason") or ""), now_iso(cfg.location.timezone))
            return _text({"marked": key, "status": status})
        if name == "show_status":
            return _text({"stats": store.stats(), "last_run": store.last_run(), "config": str(cfg.path) if cfg.path else None})
        return _text({"error": f"Unknown tool {name}"}, True)
    finally:
        store.close()


def handle_message(message: dict[str, Any]) -> dict[str, Any] | None:
    method = message.get("method")
    id_ = message.get("id")
    if method == "initialize":
        requested = ((message.get("params") or {}).get("protocolVersion")) or PROTOCOL
        version = requested if requested in {PROTOCOL, "2025-03-26", "2024-11-05"} else PROTOCOL
        return _ok(
            id_,
            {
                "protocolVersion": version,
                "capabilities": {"tools": {"listChanged": False}},
                "serverInfo": {"name": "free-piano-hunter", "version": __version__},
                "instructions": "Scan local classifieds for free weighted 88-key digital pianos.",
            },
        )
    if method == "notifications/initialized" or method == "initialized":
        return None
    if method == "ping":
        return _ok(id_, {})
    if method == "tools/list":
        return _ok(id_, {"tools": TOOLS})
    if method == "tools/call":
        params = message.get("params") or {}
        try:
            result = handle_tool(params.get("name"), params.get("arguments") or {})
            return _ok(id_, result)
        except Exception as exc:
            return _ok(id_, _text({"error": str(exc)}, True))
    if id_ is None:
        return None
    return _err(id_, -32601, f"Method not found: {method}")


def serve() -> int:
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            message = json.loads(line)
        except ValueError:
            sys.stdout.write(json.dumps(_err(None, -32700, "Parse error")) + "\n")
            sys.stdout.flush()
            continue
        reply = handle_message(message)
        if reply is not None:
            sys.stdout.write(json.dumps(reply, ensure_ascii=False) + "\n")
            sys.stdout.flush()
    return 0
