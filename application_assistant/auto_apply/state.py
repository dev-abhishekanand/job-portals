"""Local SQLite state for auto-apply quotas and daily posts."""

from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from datetime import date, datetime
from pathlib import Path


SUCCESS_STATUSES = ("applied",)


def local_today() -> str:
    return date.today().isoformat()


def local_now() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")


class AutomationStore:
    """Persist attempt history and prevent duplicate daily activity."""

    def __init__(self, db_path: str | Path):
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.initialize()

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.db_path)
        connection.row_factory = sqlite3.Row
        return connection

    @contextmanager
    def _connection(self):
        connection = self._connect()
        try:
            with connection:
                yield connection
        finally:
            connection.close()

    def initialize(self) -> None:
        with self._connection() as connection:
            connection.executescript(
                """
                CREATE TABLE IF NOT EXISTS auto_apply_attempts (
                    attempt_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    day TEXT NOT NULL,
                    portal TEXT NOT NULL,
                    slot TEXT NOT NULL,
                    job_key TEXT NOT NULL,
                    status TEXT NOT NULL,
                    reason TEXT NOT NULL DEFAULT '',
                    created_at TEXT NOT NULL,
                    UNIQUE(day, portal, job_key)
                );
                CREATE INDEX IF NOT EXISTS idx_attempts_quota
                    ON auto_apply_attempts(day, portal, status);
                CREATE INDEX IF NOT EXISTS idx_attempts_job
                    ON auto_apply_attempts(portal, job_key);

                CREATE TABLE IF NOT EXISTS daily_posts (
                    post_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    day TEXT NOT NULL UNIQUE,
                    topic TEXT NOT NULL,
                    content_hash TEXT NOT NULL,
                    status TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );
                """
            )

    # -- Auto-apply attempts -------------------------------------------------

    def record_attempt(
        self,
        portal: str,
        slot: str,
        job_key: str,
        status: str,
        reason: str = "",
        day: str | None = None,
    ) -> bool:
        """Record one attempt. Returns False if this job was already logged."""
        day = day or local_today()
        with self._connection() as connection:
            cursor = connection.execute(
                """
                INSERT OR IGNORE INTO auto_apply_attempts (
                    day, portal, slot, job_key, status, reason, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (day, portal, slot, str(job_key), status, reason, local_now()),
            )
        return cursor.rowcount > 0

    def attempt_exists(self, portal: str, job_key: str, day: str | None = None) -> bool:
        query = (
            "SELECT 1 FROM auto_apply_attempts "
            "WHERE portal=? AND job_key=?"
        )
        params: list[str] = [portal, str(job_key)]
        if day:
            query += " AND day=?"
            params.append(day)
        query += " LIMIT 1"
        with self._connection() as connection:
            return connection.execute(query, params).fetchone() is not None

    def was_applied(self, portal: str, job_key: str) -> bool:
        with self._connection() as connection:
            row = connection.execute(
                """
                SELECT 1 FROM auto_apply_attempts
                WHERE portal=? AND job_key=? AND status IN ('applied', 'already_applied')
                LIMIT 1
                """,
                (portal, str(job_key)),
            ).fetchone()
        return row is not None

    def success_count(
        self,
        portal: str,
        *,
        day: str | None = None,
        slot: str | None = None,
    ) -> int:
        query = (
            "SELECT COUNT(*) FROM auto_apply_attempts "
            "WHERE portal=? AND status='applied'"
        )
        params: list[str] = [portal]
        if day:
            query += " AND day=?"
            params.append(day)
        if slot:
            query += " AND slot=?"
            params.append(slot)
        with self._connection() as connection:
            return int(connection.execute(query, params).fetchone()[0])

    def remaining_quota(
        self,
        portal: str,
        slot: str,
        *,
        daily_limit: int,
        slot_limit: int,
        day: str | None = None,
    ) -> int:
        """Return the smaller of the remaining daily and per-slot quotas."""
        day = day or local_today()
        used_today = self.success_count(portal, day=day)
        used_slot = self.success_count(portal, day=day, slot=slot)
        return max(0, min(daily_limit - used_today, slot_limit - used_slot))

    def recent_attempts(self, limit: int = 50) -> list[dict]:
        with self._connection() as connection:
            rows = connection.execute(
                """
                SELECT day, portal, slot, job_key, status, reason, created_at
                FROM auto_apply_attempts
                ORDER BY created_at DESC
                LIMIT ?
                """,
                (max(1, min(int(limit), 500)),),
            ).fetchall()
        return [dict(row) for row in rows]

    # -- Daily posts ---------------------------------------------------------

    def post_status(self, day: str | None = None) -> str | None:
        day = day or local_today()
        with self._connection() as connection:
            row = connection.execute(
                "SELECT status FROM daily_posts WHERE day=?", (day,)
            ).fetchone()
        return row["status"] if row else None

    def published_on(self, day: str | None = None) -> bool:
        # "unverified" means the Post click went through but LinkedIn did not
        # show a confirmation.  Treat it as done so a retry cannot double-post;
        # the user can remove the row manually if they confirm it failed.
        return self.post_status(day) in ("published", "unverified")

    def record_post(
        self,
        day: str,
        topic: str,
        content_hash: str,
        status: str = "published",
    ) -> bool:
        """Store a daily post; a failed post can be retried the same day."""
        with self._connection() as connection:
            connection.execute(
                """
                INSERT INTO daily_posts (
                    day, topic, content_hash, status, created_at
                ) VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(day) DO UPDATE SET
                    topic=excluded.topic,
                    content_hash=excluded.content_hash,
                    status=excluded.status,
                    created_at=excluded.created_at
                WHERE daily_posts.status NOT IN ('published', 'unverified')
                """,
                (day, topic, content_hash, status, local_now()),
            )
        return True

    def post_history(self, limit: int = 100) -> list[dict]:
        with self._connection() as connection:
            rows = connection.execute(
                """
                SELECT day, topic, content_hash, status, created_at
                FROM daily_posts
                ORDER BY day DESC
                LIMIT ?
                """,
                (max(1, min(int(limit), 500)),),
            ).fetchall()
        return [dict(row) for row in rows]
