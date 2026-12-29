"""SQLite persistence for listings, marks, and scan runs."""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import Any

SCHEMA = """
CREATE TABLE IF NOT EXISTS listings (
    key TEXT PRIMARY KEY,
    source TEXT,
    listing_id TEXT,
    title TEXT,
    url TEXT,
    price REAL,
    status TEXT,
    score INTEGER,
    first_seen TEXT,
    last_seen TEXT,
    reviewed_at TEXT,
    reason TEXT,
    payload TEXT
);
CREATE TABLE IF NOT EXISTS runs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    started_at TEXT,
    finished_at TEXT,
    complete INTEGER,
    summary TEXT
);
CREATE TABLE IF NOT EXISTS meta (
    key TEXT PRIMARY KEY,
    value TEXT
);
"""


class Store:
    def __init__(self, path: Path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(str(self.path))
        self.conn.row_factory = sqlite3.Row
        self.conn.executescript(SCHEMA)
        self.conn.commit()

    def close(self) -> None:
        self.conn.close()

    def get(self, key: str) -> dict[str, Any] | None:
        row = self.conn.execute("SELECT * FROM listings WHERE key = ?", (key,)).fetchone()
        return self._row(row) if row else None

    def upsert_listing(self, item: dict[str, Any], seen_at: str) -> None:
        existing = self.get(item["key"])
        payload = json.dumps(item, ensure_ascii=False)
        if existing:
            status = existing.get("status") or item.get("status")
            reviewed = existing.get("reviewed_at")
            reason = existing.get("reason")
            # Keep a human mark unless the listing became free.
            became_free = existing.get("price") not in (0, None) and item.get("free_confirmed")
            if became_free:
                status = item.get("status")
                reviewed = None
            self.conn.execute(
                """
                UPDATE listings SET source=?, listing_id=?, title=?, url=?, price=?, status=?,
                    score=?, last_seen=?, reviewed_at=?, reason=?, payload=?
                WHERE key=?
                """,
                (
                    item.get("source"),
                    item.get("id"),
                    item.get("title"),
                    item.get("url"),
                    item.get("price"),
                    status,
                    item.get("score"),
                    seen_at,
                    reviewed,
                    reason,
                    payload,
                    item["key"],
                ),
            )
        else:
            self.conn.execute(
                """
                INSERT INTO listings (key, source, listing_id, title, url, price, status, score,
                    first_seen, last_seen, reviewed_at, reason, payload)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    item["key"],
                    item.get("source"),
                    item.get("id"),
                    item.get("title"),
                    item.get("url"),
                    item.get("price"),
                    item.get("status"),
                    item.get("score"),
                    seen_at,
                    seen_at,
                    None,
                    None,
                    payload,
                ),
            )
        self.conn.commit()

    def mark(self, key: str, status: str, reason: str, reviewed_at: str) -> None:
        existing = self.get(key)
        if existing:
            self.conn.execute(
                "UPDATE listings SET status=?, reason=?, reviewed_at=? WHERE key=?",
                (status, reason, reviewed_at, key),
            )
        else:
            self.conn.execute(
                """
                INSERT INTO listings (key, source, listing_id, title, url, price, status, score,
                    first_seen, last_seen, reviewed_at, reason, payload)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (key, key.split(":")[0], key.split(":")[-1], "", "", None, status, None, reviewed_at, reviewed_at, reviewed_at, reason, "{}"),
            )
        self.conn.commit()

    def list_listings(self, status: str | None = None, limit: int = 100) -> list[dict[str, Any]]:
        if status:
            rows = self.conn.execute(
                "SELECT * FROM listings WHERE status = ? ORDER BY last_seen DESC LIMIT ?",
                (status, limit),
            ).fetchall()
        else:
            rows = self.conn.execute(
                "SELECT * FROM listings ORDER BY last_seen DESC LIMIT ?",
                (limit,),
            ).fetchall()
        return [self._row(r) for r in rows]

    def record_run(self, started: str, finished: str, complete: bool, summary: dict[str, Any]) -> None:
        self.conn.execute(
            "INSERT INTO runs (started_at, finished_at, complete, summary) VALUES (?, ?, ?, ?)",
            (started, finished, 1 if complete else 0, json.dumps(summary, ensure_ascii=False)),
        )
        self.conn.execute(
            "INSERT INTO meta(key, value) VALUES('last_run', ?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
            (json.dumps(summary, ensure_ascii=False),),
        )
        self.conn.commit()

    def last_run(self) -> dict[str, Any] | None:
        row = self.conn.execute("SELECT value FROM meta WHERE key='last_run'").fetchone()
        if not row:
            return None
        try:
            return json.loads(row["value"])
        except ValueError:
            return None

    def stats(self) -> dict[str, Any]:
        counts = {
            row["status"] or "unmarked": row["n"]
            for row in self.conn.execute("SELECT status, COUNT(*) AS n FROM listings GROUP BY status")
        }
        total = self.conn.execute("SELECT COUNT(*) AS n FROM listings").fetchone()["n"]
        runs = self.conn.execute("SELECT COUNT(*) AS n FROM runs").fetchone()["n"]
        return {"listings": total, "by_status": counts, "runs": runs, "sqlite_path": str(self.path)}

    def seen_keys(self) -> dict[str, dict[str, Any]]:
        return {row["key"]: self._row(row) for row in self.conn.execute("SELECT * FROM listings")}

    @staticmethod
    def _row(row: sqlite3.Row) -> dict[str, Any]:
        data = dict(row)
        payload = data.get("payload")
        if payload:
            try:
                data["payload"] = json.loads(payload)
            except ValueError:
                pass
        return data
