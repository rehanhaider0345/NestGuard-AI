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

-- Per-hour check counts (no URLs), for "pages checked" and protection-rate stats.
CREATE TABLE IF NOT EXISTS check_stats (
    day       TEXT    NOT NULL,
    hour      INTEGER NOT NULL,
    decision  TEXT    NOT NULL,
    n         INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY (day, hour, decision)
);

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

    def record_check(self, decision: str) -> None:
        now = datetime.now()
        with self._connect() as conn:
            conn.execute(
                "INSERT INTO check_stats (day, hour, decision, n) VALUES (?, ?, ?, 1) "
                "ON CONFLICT(day, hour, decision) DO UPDATE SET n = n + 1",
                (now.strftime("%Y-%m-%d"), now.hour, decision),
            )

    def today_summary(self) -> dict:
        today = datetime.now().strftime("%Y-%m-%d")
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT decision, SUM(n) AS n FROM check_stats WHERE day = ? GROUP BY decision", (today,)
            ).fetchall()
            last = conn.execute(
                "SELECT time, domain, decision, category FROM events ORDER BY id DESC LIMIT 1"
            ).fetchone()
        counts = {r["decision"]: r["n"] for r in rows}
        return {
            "checked": sum(counts.values()),
            "safe": counts.get("safe", 0),
            "warned": counts.get("warn", 0),
            "blocked": counts.get("block", 0),
            "last_flag": dict(last) if last else None,
        }

    def delete_events(self, ids: list[int]) -> int:
        """Delete flagged-page log entries by id. Returns how many rows were removed."""
        ids = [int(i) for i in ids]
        if not ids:
            return 0
        with self._connect() as conn:
            cur = conn.execute(f"DELETE FROM events WHERE id IN ({','.join('?' * len(ids))})", ids)
            return cur.rowcount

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
