"""SQLite storage: flagged-page events (read by the dashboard) and a verdict cache."""
from __future__ import annotations

import sqlite3
import time
from datetime import datetime
from pathlib import Path
from urllib.parse import urlsplit

SCHEMA = """
CREATE TABLE IF NOT EXISTS events (
    id        INTEGER PRIMARY KEY AUTOINCREMENT,
    time      TEXT    NOT NULL,
    url       TEXT    NOT NULL,
    domain    TEXT    NOT NULL,
    decision  TEXT    NOT NULL,
    category  TEXT    NOT NULL,
    reason    TEXT    NOT NULL,
    age       INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_events_time ON events(time);

CREATE TABLE IF NOT EXISTS verdict_cache (
    key       TEXT PRIMARY KEY,
    decision  TEXT NOT NULL,
    category  TEXT NOT NULL,
    reason    TEXT NOT NULL,
    created   REAL NOT NULL
);
"""


class Database:
    def __init__(self, path: Path | str):
        self.path = str(path)
        with self._connect() as conn:
            conn.execute("PRAGMA journal_mode=WAL")
            conn.executescript(SCHEMA)

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.path, timeout=10)
        conn.row_factory = sqlite3.Row
        return conn

    def log_event(self, url: str, verdict: dict, age: int) -> None:
        with self._connect() as conn:
            conn.execute(
                "INSERT INTO events (time, url, domain, decision, category, reason, age) "
                "VALUES (?, ?, ?, ?, ?, ?, ?)",
                (
                    datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                    url,
                    urlsplit(url).hostname or "",
                    verdict["decision"],
                    verdict["category"],
                    verdict["reason"],
                    age,
                ),
            )

    def events(self) -> list[dict]:
        with self._connect() as conn:
            rows = conn.execute("SELECT * FROM events ORDER BY time DESC, id DESC").fetchall()
        return [dict(r) for r in rows]

    def cache_get(self, key: str, ttl_hours: float) -> dict | None:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT decision, category, reason, created FROM verdict_cache WHERE key = ?", (key,)
            ).fetchone()
        if row is None or time.time() - row["created"] > ttl_hours * 3600:
            return None
        return {"decision": row["decision"], "category": row["category"], "reason": row["reason"]}

    def cache_put(self, key: str, verdict: dict) -> None:
        with self._connect() as conn:
            conn.execute(
                "INSERT OR REPLACE INTO verdict_cache (key, decision, category, reason, created) "
                "VALUES (?, ?, ?, ?, ?)",
                (key, verdict["decision"], verdict["category"], verdict["reason"], time.time()),
            )
