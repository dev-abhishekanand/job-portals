import csv
import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit
from uuid import uuid4


DEFAULT_DB_PATH = Path(__file__).resolve().parent.parent / "data" / "job_tracker.db"
APPLICATION_STATUSES = (
    "not_applied",
    "applied",
    "assessment",
    "interview",
    "offer",
    "rejected",
    "withdrawn",
)


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def normalize_url(url: str) -> str:
    if not url:
        return ""
    try:
        parts = urlsplit(str(url).strip())
        if not parts.scheme or not parts.netloc:
            return str(url).strip()
        return urlunsplit((
            parts.scheme.lower(),
            parts.netloc.lower(),
            parts.path.rstrip("/"),
            parts.query,
            "",
        ))
    except ValueError:
        return str(url).strip()


def job_identity(job: dict) -> str | None:
    source = str(job.get("source") or "").strip().lower()
    source_id = str(job.get("source_id") or "").strip()
    if source and source_id:
        return f"source:{source}:{source_id}"
    url = normalize_url(job.get("job_url") or "")
    if url:
        return f"url:{url}"
    return None


class JobTracker:
    def __init__(self, db_path: str | Path = DEFAULT_DB_PATH):
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.initialize()

    def _connect(self):
        connection = sqlite3.connect(self.db_path)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        return connection

    @contextmanager
    def _connection(self):
        connection = self._connect()
        try:
            with connection:
                yield connection
        finally:
            connection.close()

    def initialize(self):
        with self._connection() as connection:
            connection.executescript("""
                CREATE TABLE IF NOT EXISTS scan_runs (
                    scan_id TEXT PRIMARY KEY,
                    started_at TEXT NOT NULL,
                    completed_at TEXT NOT NULL,
                    companies_scanned INTEGER NOT NULL,
                    fetch_failures INTEGER NOT NULL,
                    fetched_jobs INTEGER NOT NULL,
                    unique_jobs INTEGER NOT NULL,
                    new_jobs INTEGER NOT NULL,
                    skipped_jobs INTEGER NOT NULL,
                    scan_status TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS jobs (
                    identity_key TEXT PRIMARY KEY,
                    source_id TEXT,
                    source TEXT,
                    company TEXT,
                    title TEXT,
                    description TEXT,
                    location TEXT,
                    workplace_type TEXT,
                    employment_type TEXT,
                    min_experience REAL,
                    max_experience REAL,
                    job_url TEXT,
                    published_at TEXT,
                    match_status TEXT NOT NULL,
                    score INTEGER NOT NULL,
                    matched_skills TEXT NOT NULL DEFAULT '[]',
                    rejection_reasons TEXT NOT NULL DEFAULT '[]',
                    match_reasons TEXT NOT NULL DEFAULT '[]',
                    first_seen_at TEXT NOT NULL,
                    last_seen_at TEXT NOT NULL,
                    last_seen_scan_id TEXT NOT NULL,
                    scan_count INTEGER NOT NULL DEFAULT 1,
                    application_status TEXT NOT NULL DEFAULT 'not_applied',
                    applied_at TEXT,
                    follow_up_date TEXT,
                    notes TEXT NOT NULL DEFAULT '',
                    FOREIGN KEY(last_seen_scan_id) REFERENCES scan_runs(scan_id)
                        DEFERRABLE INITIALLY DEFERRED
                );

                CREATE TABLE IF NOT EXISTS scan_run_jobs (
                    scan_id TEXT NOT NULL,
                    identity_key TEXT NOT NULL,
                    match_status TEXT NOT NULL,
                    score INTEGER NOT NULL,
                    PRIMARY KEY(scan_id, identity_key),
                    FOREIGN KEY(scan_id) REFERENCES scan_runs(scan_id)
                        ON DELETE CASCADE,
                    FOREIGN KEY(identity_key) REFERENCES jobs(identity_key)
                        ON DELETE CASCADE
                );

                CREATE INDEX IF NOT EXISTS idx_jobs_match_status
                    ON jobs(match_status);
                CREATE INDEX IF NOT EXISTS idx_jobs_application_status
                    ON jobs(application_status);
                CREATE INDEX IF NOT EXISTS idx_jobs_first_seen
                    ON jobs(first_seen_at);
                CREATE INDEX IF NOT EXISTS idx_jobs_follow_up
                    ON jobs(follow_up_date);
            """)

    def record_scan(
        self,
        scored_jobs: list[dict],
        companies_scanned: int,
        fetch_failures: int,
        fetched_jobs: int,
    ) -> dict:
        scan_id = str(uuid4())
        started_at = utc_now()
        completed_at = utc_now()
        new_jobs = []
        skipped_jobs = 0
        unique_count = len(scored_jobs)
        scan_status = "partial" if fetch_failures else "success"

        with self._connection() as connection:
            connection.execute("BEGIN")
            connection.execute(
                """
                INSERT INTO scan_runs (
                    scan_id, started_at, completed_at, companies_scanned,
                    fetch_failures, fetched_jobs, unique_jobs, new_jobs,
                    skipped_jobs, scan_status
                ) VALUES (?, ?, ?, ?, ?, ?, ?, 0, 0, ?)
                """,
                (
                    scan_id, started_at, completed_at, companies_scanned,
                    fetch_failures, fetched_jobs, unique_count, scan_status,
                ),
            )

            for item in scored_jobs:
                job = item["job"]
                result = item["result"]
                identity = job_identity(job)
                if not identity:
                    skipped_jobs += 1
                    continue

                existing = connection.execute(
                    "SELECT identity_key FROM jobs WHERE identity_key = ?",
                    (identity,),
                ).fetchone()

                values = (
                    str(job.get("source_id") or ""),
                    str(job.get("source") or ""),
                    str(job.get("company") or ""),
                    str(job.get("title") or ""),
                    str(job.get("description") or ""),
                    str(job.get("location") or ""),
                    str(job.get("workplace_type") or ""),
                    str(job.get("employment_type") or ""),
                    job.get("min_experience"),
                    job.get("max_experience"),
                    str(job.get("job_url") or ""),
                    str(job.get("published_at") or ""),
                    str(result.get("status") or "potential"),
                    int(result.get("score") or 0),
                    json.dumps(result.get("matched_skills", []), ensure_ascii=False),
                    json.dumps(result.get("rejection_reasons", []), ensure_ascii=False),
                    json.dumps(result.get("match_reasons", []), ensure_ascii=False),
                )

                if existing is None:
                    connection.execute(
                        """
                        INSERT INTO jobs (
                            identity_key, source_id, source, company, title,
                            description, location, workplace_type, employment_type,
                            min_experience, max_experience, job_url, published_at,
                            match_status, score, matched_skills, rejection_reasons,
                            match_reasons, first_seen_at, last_seen_at,
                            last_seen_scan_id, scan_count
                        ) VALUES (
                            ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?,
                            ?, ?, ?, ?, 1
                        )
                        """,
                        (identity, *values, started_at, completed_at, scan_id),
                    )
                    new_jobs.append(item)
                else:
                    connection.execute(
                        """
                        UPDATE jobs SET
                            source_id=?, source=?, company=?, title=?, description=?,
                            location=?, workplace_type=?, employment_type=?,
                            min_experience=?, max_experience=?, job_url=?, published_at=?,
                            match_status=?, score=?, matched_skills=?,
                            rejection_reasons=?, match_reasons=?, last_seen_at=?,
                            last_seen_scan_id=?, scan_count=scan_count+1
                        WHERE identity_key=?
                        """,
                        (*values, completed_at, scan_id, identity),
                    )

                connection.execute(
                    """
                    INSERT INTO scan_run_jobs (
                        scan_id, identity_key, match_status, score
                    ) VALUES (?, ?, ?, ?)
                    """,
                    (scan_id, identity, result.get("status", "potential"),
                     int(result.get("score") or 0)),
                )

            connection.execute(
                """
                UPDATE scan_runs
                SET new_jobs=?, skipped_jobs=?
                WHERE scan_id=?
                """,
                (len(new_jobs), skipped_jobs, scan_id),
            )

        return {
            "scan_id": scan_id,
            "new_jobs": new_jobs,
            "new_count": len(new_jobs),
            "skipped_jobs": skipped_jobs,
            "scan_status": scan_status,
        }

    def list_jobs(
        self,
        match_status: str | None = None,
        application_status: str | None = None,
        limit: int = 100,
    ) -> list[dict]:
        query = "SELECT * FROM jobs WHERE 1=1"
        params = []
        if match_status:
            query += " AND match_status = ?"
            params.append(match_status)
        if application_status:
            query += " AND application_status = ?"
            params.append(application_status)
        query += " ORDER BY score DESC, first_seen_at DESC LIMIT ?"
        params.append(limit)
        with self._connection() as connection:
            rows = connection.execute(query, params).fetchall()
        return [dict(row) for row in rows]

    def update_application(
        self,
        job_url: str,
        status: str,
        applied_at: str | None = None,
        follow_up_date: str | None = None,
        notes: str | None = None,
        clear_follow_up: bool = False,
    ) -> bool:
        if status not in APPLICATION_STATUSES:
            raise ValueError(
                f"Invalid status. Choose one of: {', '.join(APPLICATION_STATUSES)}"
            )
        normalized = normalize_url(job_url)
        with self._connection() as connection:
            row = connection.execute(
                "SELECT identity_key FROM jobs WHERE job_url = ?",
                (normalized,),
            ).fetchone()
            if row is None:
                row = connection.execute(
                    "SELECT identity_key FROM jobs WHERE job_url = ?",
                    (str(job_url).strip(),),
                ).fetchone()
            if row is None:
                return False

            updates = ["application_status = ?"]
            params = [status]
            if applied_at is not None:
                updates.append("applied_at = ?")
                params.append(applied_at)
            if follow_up_date is not None:
                updates.append("follow_up_date = ?")
                params.append(follow_up_date)
            elif clear_follow_up:
                updates.append("follow_up_date = NULL")
            if notes is not None:
                updates.append("notes = ?")
                params.append(notes)
            params.append(row["identity_key"])
            connection.execute(
                f"UPDATE jobs SET {', '.join(updates)} WHERE identity_key = ?",
                params,
            )
        return True

    def new_matches(self, days: int = 1) -> dict[str, list[dict]]:
        cutoff = (datetime.now(timezone.utc) - timedelta(days=days)).isoformat(
            timespec="seconds"
        )
        with self._connection() as connection:
            rows = connection.execute(
                """
                SELECT * FROM jobs
                WHERE first_seen_at >= ? AND match_status IN ('strong', 'potential')
                ORDER BY score DESC, first_seen_at DESC
                """,
                (cutoff,),
            ).fetchall()
        result = {"strong": [], "potential": []}
        for row in rows:
            result[row["match_status"]].append(dict(row))
        return result

    def upcoming_follow_ups(self, days: int = 7) -> list[dict]:
        end_date = (datetime.now(timezone.utc).date() + timedelta(days=days)).isoformat()
        with self._connection() as connection:
            rows = connection.execute(
                """
                SELECT * FROM jobs
                WHERE follow_up_date IS NOT NULL
                  AND follow_up_date <= ?
                  AND application_status NOT IN ('offer', 'rejected', 'withdrawn')
                ORDER BY follow_up_date ASC, score DESC
                """,
                (end_date,),
            ).fetchall()
        return [dict(row) for row in rows]

    def export_csv(self, output_path: str | Path, shortlisted_only: bool = False):
        query = "SELECT * FROM jobs"
        if shortlisted_only:
            query += " WHERE match_status IN ('strong', 'potential')"
        query += " ORDER BY score DESC, first_seen_at DESC"
        with self._connection() as connection:
            rows = connection.execute(query).fetchall()
        output = Path(output_path)
        output.parent.mkdir(parents=True, exist_ok=True)
        if not rows:
            output.write_text("", encoding="utf-8")
            return 0
        with output.open("w", newline="", encoding="utf-8-sig") as file:
            writer = csv.DictWriter(file, fieldnames=list(rows[0].keys()))
            writer.writeheader()
            for row in rows:
                writer.writerow(dict(row))
        return len(rows)
