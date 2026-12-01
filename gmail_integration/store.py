"""Minimal Gmail metadata and human-review queue stored in the local tracker DB."""

import sqlite3
from pathlib import Path
from datetime import datetime, timezone

DEFAULT_DB_PATH = Path(__file__).resolve().parent.parent / "data" / "job_tracker.db"


def now_utc():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class GmailStore:
    def __init__(self, db_path=DEFAULT_DB_PATH):
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.initialize()

    def connect(self):
        connection = sqlite3.connect(self.db_path)
        connection.row_factory = sqlite3.Row
        return connection

    def initialize(self):
        with self.connect() as db:
            db.executescript("""
                CREATE TABLE IF NOT EXISTS gmail_messages (
                    message_id TEXT PRIMARY KEY, thread_id TEXT NOT NULL DEFAULT '',
                    received_at TEXT NOT NULL DEFAULT '', sender TEXT NOT NULL DEFAULT '',
                    subject TEXT NOT NULL DEFAULT '', snippet TEXT NOT NULL DEFAULT '',
                    gmail_url TEXT NOT NULL DEFAULT '', category TEXT NOT NULL DEFAULT 'other',
                    proposed_status TEXT, confidence TEXT NOT NULL DEFAULT 'low',
                    reason TEXT NOT NULL DEFAULT '', matched_job_url TEXT NOT NULL DEFAULT '',
                    matched_company TEXT NOT NULL DEFAULT '', matched_title TEXT NOT NULL DEFAULT '',
                    review_status TEXT NOT NULL DEFAULT 'pending', reviewed_at TEXT,
                    imported_at TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_gmail_review ON gmail_messages(review_status, received_at);
                CREATE TABLE IF NOT EXISTS gmail_sync_state (
                    state_key TEXT PRIMARY KEY, state_value TEXT NOT NULL, updated_at TEXT NOT NULL
                );
            """)

    def save_message(self, message):
        with self.connect() as db:
            db.execute("""INSERT INTO gmail_messages (
                message_id, thread_id, received_at, sender, subject, snippet, gmail_url,
                category, proposed_status, confidence, reason, matched_job_url,
                matched_company, matched_title, review_status, imported_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'pending', ?)
            ON CONFLICT(message_id) DO UPDATE SET
                thread_id=excluded.thread_id, received_at=excluded.received_at,
                sender=excluded.sender, subject=excluded.subject, snippet=excluded.snippet,
                gmail_url=excluded.gmail_url, category=excluded.category,
                proposed_status=excluded.proposed_status, confidence=excluded.confidence,
                reason=excluded.reason, matched_job_url=excluded.matched_job_url,
                matched_company=excluded.matched_company, matched_title=excluded.matched_title""",
                (message.get("message_id", ""), message.get("thread_id", ""), message.get("received_at", ""),
                 message.get("sender", ""), message.get("subject", ""), message.get("snippet", "")[:1200],
                 message.get("gmail_url", ""), message.get("category", "other"), message.get("proposed_status"),
                 message.get("confidence", "low"), message.get("reason", ""), message.get("matched_job_url", ""),
                 message.get("matched_company", ""), message.get("matched_title", ""), now_utc()))

    def list_messages(self, review_status=None, limit=100):
        query, params = "SELECT * FROM gmail_messages", []
        if review_status:
            query += " WHERE review_status=?"
            params.append(review_status)
        query += " ORDER BY received_at DESC LIMIT ?"
        params.append(max(1, min(int(limit), 500)))
        with self.connect() as db:
            return [dict(row) for row in db.execute(query, params).fetchall()]

    def set_review_status(self, message_id, status):
        if status not in ("approved", "ignored"):
            raise ValueError("Review status must be approved or ignored")
        with self.connect() as db:
            cursor = db.execute("UPDATE gmail_messages SET review_status=?, reviewed_at=? WHERE message_id=? AND review_status='pending'", (status, now_utc(), message_id))
            return cursor.rowcount == 1

    def get_state(self, key, default=""):
        with self.connect() as db:
            row = db.execute("SELECT state_value FROM gmail_sync_state WHERE state_key=?", (key,)).fetchone()
            return row[0] if row else default

    def set_state(self, key, value):
        with self.connect() as db:
            db.execute("INSERT INTO gmail_sync_state(state_key,state_value,updated_at) VALUES(?,?,?) ON CONFLICT(state_key) DO UPDATE SET state_value=excluded.state_value, updated_at=excluded.updated_at", (key, str(value), now_utc()))

    def counts(self):
        with self.connect() as db:
            rows = db.execute("SELECT review_status, COUNT(*) AS total FROM gmail_messages GROUP BY review_status").fetchall()
        result = {"pending": 0, "approved": 0, "ignored": 0}
        result.update({row["review_status"]: row["total"] for row in rows})
        return result
