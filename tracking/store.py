import csv
import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit
from uuid import uuid4

from discovery.fingerprint import job_fingerprint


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

OUTREACH_STAGES = ("initial", "follow_up_1", "follow_up_2", "final")
OUTREACH_NEXT_STAGE = {
    "initial": "follow_up_1",
    "follow_up_1": "follow_up_2",
    "follow_up_2": "final",
    "final": None,
}
OUTREACH_FOLLOW_UP_DAYS = {
    "initial": 3,
    "follow_up_1": 4,
    "follow_up_2": 7,
}
OUTREACH_STATUSES = ("active", "replied", "closed", "paused")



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
                    fingerprint TEXT,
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
                    applied_via TEXT NOT NULL DEFAULT '',
                    application_id TEXT NOT NULL DEFAULT '',
                    recruiter TEXT NOT NULL DEFAULT '',
                    resume_version TEXT NOT NULL DEFAULT '',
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

                CREATE TABLE IF NOT EXISTS application_events (
                    event_id TEXT PRIMARY KEY,
                    identity_key TEXT NOT NULL,
                    status TEXT NOT NULL,
                    changed_at TEXT NOT NULL,
                    applied_at TEXT,
                    follow_up_date TEXT,
                    notes TEXT NOT NULL DEFAULT '',
                    applied_via TEXT NOT NULL DEFAULT '',
                    application_id TEXT NOT NULL DEFAULT '',
                    recruiter TEXT NOT NULL DEFAULT '',
                    resume_version TEXT NOT NULL DEFAULT '',
                    FOREIGN KEY(identity_key) REFERENCES jobs(identity_key)
                        ON DELETE CASCADE
                );
                CREATE INDEX IF NOT EXISTS idx_application_events_identity
                    ON application_events(identity_key, changed_at);

                CREATE TABLE IF NOT EXISTS scan_failures (
                    scan_id TEXT NOT NULL,
                    company TEXT NOT NULL,
                    ats TEXT NOT NULL DEFAULT '',
                    error TEXT NOT NULL DEFAULT '',
                    attempts INTEGER NOT NULL DEFAULT 1,
                    PRIMARY KEY(scan_id, company),
                    FOREIGN KEY(scan_id) REFERENCES scan_runs(scan_id)
                        ON DELETE CASCADE
                );
                CREATE INDEX IF NOT EXISTS idx_scan_failures_scan
                    ON scan_failures(scan_id);

                CREATE TABLE IF NOT EXISTS outreach_contacts (
                    outreach_id TEXT PRIMARY KEY,
                    identity_key TEXT NOT NULL,
                    contact_name TEXT NOT NULL DEFAULT '',
                    contact_role TEXT NOT NULL DEFAULT '',
                    contact_url TEXT NOT NULL DEFAULT '',
                    channel TEXT NOT NULL DEFAULT 'linkedin_message',
                    stage TEXT NOT NULL DEFAULT 'initial',
                    status TEXT NOT NULL DEFAULT 'active',
                    created_at TEXT NOT NULL,
                    next_follow_up TEXT,
                    notes TEXT NOT NULL DEFAULT '',
                    FOREIGN KEY(identity_key) REFERENCES jobs(identity_key)
                        ON DELETE CASCADE
                );
                CREATE INDEX IF NOT EXISTS idx_outreach_status_due
                    ON outreach_contacts(status, next_follow_up);
                CREATE INDEX IF NOT EXISTS idx_outreach_identity
                    ON outreach_contacts(identity_key);

                CREATE TABLE IF NOT EXISTS outreach_events (
                    event_id TEXT PRIMARY KEY,
                    outreach_id TEXT NOT NULL,
                    stage TEXT NOT NULL,
                    channel TEXT NOT NULL DEFAULT '',
                    message TEXT NOT NULL DEFAULT '',
                    sent_at TEXT NOT NULL,
                    FOREIGN KEY(outreach_id) REFERENCES outreach_contacts(outreach_id)
                        ON DELETE CASCADE
                );
                CREATE INDEX IF NOT EXISTS idx_outreach_events_contact
                    ON outreach_events(outreach_id, sent_at);
            """)
            columns = {
                row["name"] for row in connection.execute("PRAGMA table_info(jobs)")
            }
            for column, declaration in (
                ("fingerprint", "TEXT"),
                ("applied_via", "TEXT NOT NULL DEFAULT ''"),
                ("application_id", "TEXT NOT NULL DEFAULT ''"),
                ("recruiter", "TEXT NOT NULL DEFAULT ''"),
                ("resume_version", "TEXT NOT NULL DEFAULT ''"),
            ):
                if column not in columns:
                    connection.execute(
                        f"ALTER TABLE jobs ADD COLUMN {column} {declaration}"
                    )

            connection.execute(
                "CREATE INDEX IF NOT EXISTS idx_jobs_fingerprint "
                "ON jobs(fingerprint)"
            )

            # Backfill fingerprints for rows saved before the column existed so
            # applied-status propagation works on the existing history.
            legacy_rows = connection.execute(
                "SELECT identity_key, company, title, location FROM jobs "
                "WHERE fingerprint IS NULL OR fingerprint = ''"
            ).fetchall()
            for row in legacy_rows:
                fingerprint = job_fingerprint(dict(row))
                if fingerprint:
                    connection.execute(
                        "UPDATE jobs SET fingerprint = ? WHERE identity_key = ?",
                        (fingerprint, row["identity_key"]),
                    )

            # Existing databases may already contain an actioned job and a
            # not-applied duplicate from another board.  Propagate the status
            # so those duplicates leave the review queue.
            applied_rows = connection.execute(
                """
                SELECT fingerprint, application_status, applied_at, source
                FROM jobs
                WHERE fingerprint IS NOT NULL
                  AND application_status != 'not_applied'
                ORDER BY CASE application_status
                    WHEN 'offer' THEN 5
                    WHEN 'interview' THEN 4
                    WHEN 'assessment' THEN 3
                    WHEN 'applied' THEN 2
                    WHEN 'rejected' THEN 1
                    WHEN 'withdrawn' THEN 1
                    ELSE 0
                END DESC
                """
            ).fetchall()
            for row in applied_rows:
                connection.execute(
                    """
                    UPDATE jobs SET
                        application_status=?,
                        applied_at=COALESCE(?, applied_at)
                    WHERE fingerprint=?
                      AND application_status='not_applied'
                    """,
                    (
                        row["application_status"],
                        row["applied_at"],
                        row["fingerprint"],
                    ),
                )

            event_columns = {
                row["name"] for row in connection.execute(
                    "PRAGMA table_info(application_events)"
                )
            }
            for column, declaration in (
                ("applied_via", "TEXT NOT NULL DEFAULT ''"),
                ("application_id", "TEXT NOT NULL DEFAULT ''"),
                ("recruiter", "TEXT NOT NULL DEFAULT ''"),
                ("resume_version", "TEXT NOT NULL DEFAULT ''"),
            ):
                if column not in event_columns:
                    connection.execute(
                        f"ALTER TABLE application_events ADD COLUMN {column} {declaration}"
                    )

    def record_scan(
        self,
        scored_jobs: list[dict],
        companies_scanned: int,
        fetch_failures: int,
        fetched_jobs: int,
        fetch_failure_details: list[dict] | None = None,
    ) -> dict:
        scan_id = str(uuid4())
        started_at = utc_now()
        completed_at = utc_now()
        new_jobs = []
        skipped_jobs = 0
        unique_count = len(scored_jobs)
        if fetch_failures and not fetched_jobs and companies_scanned:
            scan_status = "failed"
        elif fetch_failures:
            scan_status = "partial"
        else:
            scan_status = "success"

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

            for failure in fetch_failure_details or []:
                if not isinstance(failure, dict):
                    continue
                company = str(failure.get("company") or "").strip()
                if not company:
                    continue
                connection.execute(
                    """
                    INSERT OR REPLACE INTO scan_failures (
                        scan_id, company, ats, error, attempts
                    ) VALUES (?, ?, ?, ?, ?)
                    """,
                    (
                        scan_id,
                        company,
                        str(failure.get("ats") or ""),
                        str(failure.get("error") or ""),
                        max(1, int(failure.get("attempts") or 1)),
                    ),
                )

            for item in scored_jobs:
                job = item["job"]
                result = item["result"]
                identity = job_identity(job)
                if not identity:
                    skipped_jobs += 1
                    continue

                fingerprint = job_fingerprint(job)

                existing = connection.execute(
                    "SELECT identity_key FROM jobs WHERE identity_key = ?",
                    (identity,),
                ).fetchone()

                # A repost can receive a new source id/URL.  Carry over an
                # existing application status so it cannot return to the queue
                # as a brand-new, not-applied job.
                inherited = None
                if existing is None and fingerprint:
                    inherited = connection.execute(
                        """
                        SELECT application_status, applied_at, notes,
                               applied_via, application_id, recruiter,
                               resume_version
                        FROM jobs
                        WHERE fingerprint = ?
                          AND application_status != 'not_applied'
                        ORDER BY COALESCE(applied_at, '') DESC,
                                 last_seen_at DESC
                        LIMIT 1
                        """,
                        (fingerprint,),
                    ).fetchone()

                values = (
                    fingerprint,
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
                            identity_key, fingerprint, source_id, source, company,
                            title, description, location, workplace_type,
                            employment_type, min_experience, max_experience, job_url,
                            published_at, match_status, score, matched_skills,
                            rejection_reasons, match_reasons, first_seen_at,
                            last_seen_at, last_seen_scan_id, scan_count
                        ) VALUES (
                            ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?,
                            ?, ?, ?, ?, ?, 1
                        )
                        """,
                        (identity, *values, started_at, completed_at, scan_id),
                    )
                    if inherited is not None:
                        connection.execute(
                            """
                            UPDATE jobs SET
                                application_status=?, applied_at=?, notes=?,
                                applied_via=?, application_id=?, recruiter=?,
                                resume_version=?
                            WHERE identity_key=?
                            """,
                            (
                                inherited["application_status"],
                                inherited["applied_at"],
                                inherited["notes"],
                                inherited["applied_via"],
                                inherited["application_id"],
                                inherited["recruiter"],
                                inherited["resume_version"],
                                identity,
                            ),
                        )
                    else:
                        new_jobs.append(item)
                else:
                    connection.execute(
                        """
                        UPDATE jobs SET
                            fingerprint=?,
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

    def add_manual_job(
        self, company: str, title: str, job_url: str, location: str = "",
        source: str = "manual", description: str = "",
    ) -> bool:
        """Save a job found outside the scanner so it can be tracked too."""
        if not company.strip() or not title.strip() or not job_url.strip():
            raise ValueError("Company, title and job URL are required.")
        normalized_url = normalize_url(job_url)
        identity = f"url:{normalized_url}"
        now = utc_now()
        scan_id = str(uuid4())
        with self._connection() as connection:
            existing = connection.execute(
                "SELECT identity_key FROM jobs WHERE job_url = ? OR identity_key = ?",
                (normalized_url, identity),
            ).fetchone()
            if existing:
                return False
            connection.execute(
                """INSERT INTO scan_runs (
                    scan_id, started_at, completed_at, companies_scanned,
                    fetch_failures, fetched_jobs, unique_jobs, new_jobs,
                    skipped_jobs, scan_status
                ) VALUES (?, ?, ?, 0, 0, 1, 1, 1, 0, 'manual')""",
                (scan_id, now, now),
            )
            connection.execute(
                """INSERT INTO jobs (
                    identity_key, source_id, source, company, title, description,
                    location, workplace_type, employment_type, job_url, published_at,
                    match_status, score, matched_skills, rejection_reasons,
                    match_reasons, first_seen_at, last_seen_at, last_seen_scan_id,
                    scan_count
                ) VALUES (?, '', ?, ?, ?, ?, ?, '', '', ?, '', 'potential', 0,
                    '[]', '[]', '[]', ?, ?, ?, 1)""",
                (identity, source or "manual", company.strip(), title.strip(),
                 description, location, normalized_url, now, now, scan_id),
            )
        return True

    def update_application(
        self,
        job_url: str,
        status: str,
        applied_at: str | None = None,
        follow_up_date: str | None = None,
        notes: str | None = None,
        clear_follow_up: bool = False,
        applied_via: str | None = None,
        application_id: str | None = None,
        recruiter: str | None = None,
        resume_version: str | None = None,
    ) -> bool:
        if status not in APPLICATION_STATUSES:
            raise ValueError(
                f"Invalid status. Choose one of: {', '.join(APPLICATION_STATUSES)}"
            )
        if status == "applied" and applied_at is None:
            applied_at = datetime.now().date().isoformat()
        normalized = normalize_url(job_url)
        with self._connection() as connection:
            row = connection.execute(
                "SELECT * FROM jobs WHERE job_url = ?",
                (normalized,),
            ).fetchone()
            if row is None:
                row = connection.execute(
                    "SELECT * FROM jobs WHERE job_url = ?",
                    (str(job_url).strip(),),
                ).fetchone()
            if row is None:
                return False

            new_follow_up = None if clear_follow_up else (
                follow_up_date if follow_up_date is not None else row["follow_up_date"]
            )
            new_notes = notes if notes is not None else row["notes"]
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
            for column, value in (
                ("notes", notes), ("applied_via", applied_via),
                ("application_id", application_id), ("recruiter", recruiter),
                ("resume_version", resume_version),
            ):
                if value is not None:
                    updates.append(f"{column} = ?")
                    params.append(value)
            params.append(row["identity_key"])
            connection.execute(
                f"UPDATE jobs SET {', '.join(updates)} WHERE identity_key = ?",
                params,
            )

            # Keep the same application status on reposts that share the
            # company + title + location fingerprint.  Otherwise approving a
            # Gmail confirmation or marking one URL as applied leaves another
            # copy of the same role in the not-applied queue.
            fingerprint = row["fingerprint"]
            if not fingerprint:
                fingerprint = job_fingerprint(dict(row))
                if fingerprint:
                    connection.execute(
                        "UPDATE jobs SET fingerprint = ? WHERE identity_key = ?",
                        (fingerprint, row["identity_key"]),
                    )
            if fingerprint:
                connection.execute(
                    """
                    UPDATE jobs SET
                        application_status=?,
                        applied_at=COALESCE(?, applied_at)
                    WHERE fingerprint=?
                      AND identity_key != ?
                    """,
                    (
                        status,
                        applied_at,
                        fingerprint,
                        row["identity_key"],
                    ),
                )

            connection.execute(
                """INSERT INTO application_events (
                    event_id, identity_key, status, changed_at, applied_at,
                    follow_up_date, notes, applied_via, application_id,
                    recruiter, resume_version
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    str(uuid4()), row["identity_key"], status, utc_now(),
                    applied_at if applied_at is not None else row["applied_at"],
                    new_follow_up, new_notes,
                    applied_via if applied_via is not None else row["applied_via"],
                    application_id if application_id is not None else row["application_id"],
                    recruiter if recruiter is not None else row["recruiter"],
                    resume_version if resume_version is not None else row["resume_version"],
                ),
            )
        return True

    def list_applications(self, status: str | None = None, limit: int = 100) -> list[dict]:
        query = "SELECT * FROM jobs WHERE application_status != 'not_applied'"
        params = []
        if status:
            if status not in APPLICATION_STATUSES:
                raise ValueError(f"Invalid status: {status}")
            query += " AND application_status = ?"
            params.append(status)
        query += " ORDER BY COALESCE(applied_at, first_seen_at) DESC, score DESC LIMIT ?"
        params.append(max(1, limit))
        with self._connection() as connection:
            rows = connection.execute(query, params).fetchall()
        return [dict(row) for row in rows]

    def application_history(self, job_url: str) -> list[dict]:
        normalized = normalize_url(job_url)
        with self._connection() as connection:
            job = connection.execute(
                "SELECT identity_key FROM jobs WHERE job_url = ? OR job_url = ?",
                (normalized, str(job_url).strip()),
            ).fetchone()
            if not job:
                return []
            rows = connection.execute(
                """SELECT status, changed_at, applied_at, follow_up_date, notes,
                          applied_via, application_id, recruiter, resume_version
                   FROM application_events WHERE identity_key = ?
                   ORDER BY changed_at ASC""",
                (job["identity_key"],),
            ).fetchall()
        return [dict(row) for row in rows]

    def application_histories(self, identity_keys: list[str]) -> dict[str, list[dict]]:
        """Fetch application-event histories for multiple jobs in one query."""
        keys = list(dict.fromkeys(str(key) for key in identity_keys if key))
        if not keys:
            return {}
        placeholders = ",".join("?" for _ in keys)
        with self._connection() as connection:
            rows = connection.execute(
                f"""SELECT identity_key, status, changed_at, applied_at,
                           follow_up_date, notes, applied_via, application_id,
                           recruiter, resume_version
                    FROM application_events
                    WHERE identity_key IN ({placeholders})
                    ORDER BY changed_at ASC""",
                keys,
            ).fetchall()
        histories = {key: [] for key in keys}
        for row in rows:
            event = dict(row)
            histories[event.pop("identity_key")].append(event)
        return histories

    def application_dashboard(self) -> dict:
        with self._connection() as connection:
            rows = connection.execute(
                """SELECT application_status, COUNT(*) AS total FROM jobs
                   GROUP BY application_status"""
            ).fetchall()
            due = connection.execute(
                """SELECT COUNT(*) FROM jobs WHERE follow_up_date IS NOT NULL
                   AND follow_up_date <= ?
                   AND application_status NOT IN ('offer','rejected','withdrawn')""",
                (datetime.now().date().isoformat(),),
            ).fetchone()[0]
            total = connection.execute(
                "SELECT COUNT(*) FROM jobs WHERE application_status != 'not_applied'"
            ).fetchone()[0]
        counts = {status: 0 for status in APPLICATION_STATUSES}
        counts.update({row["application_status"]: row["total"] for row in rows})
        return {"total_applications": total, "by_status": counts, "due_follow_ups": due}

    def recent_scan_runs(self, limit: int = 10) -> list[dict]:
        """Return the latest discovery runs for dashboard reporting."""
        with self._connection() as connection:
            rows = connection.execute(
                """SELECT scan_id, started_at, completed_at, companies_scanned,
                          fetch_failures, fetched_jobs, unique_jobs, new_jobs,
                          skipped_jobs, scan_status
                   FROM scan_runs
                   ORDER BY completed_at DESC
                   LIMIT ?""",
                (max(1, min(int(limit), 100)),),
            ).fetchall()
        return [dict(row) for row in rows]

    def recent_scan_failures(self, limit: int = 50) -> list[dict]:
        """Return per-company fetch failures for recent scans, newest first."""
        with self._connection() as connection:
            rows = connection.execute(
                """SELECT f.scan_id, f.company, f.ats, f.error, f.attempts,
                          r.completed_at
                   FROM scan_failures f
                   JOIN scan_runs r ON r.scan_id = f.scan_id
                   ORDER BY r.completed_at DESC, f.company ASC
                   LIMIT ?""",
                (max(1, min(int(limit), 500)),),
            ).fetchall()
        return [dict(row) for row in rows]

    def get_job(self, job_url: str) -> dict | None:
        """Look up one saved job by its application URL."""
        normalized = normalize_url(job_url)
        with self._connection() as connection:
            row = connection.execute(
                "SELECT * FROM jobs WHERE job_url = ? OR job_url = ? LIMIT 1",
                (normalized, str(job_url).strip()),
            ).fetchone()
        return dict(row) if row else None

    def add_outreach(
        self,
        job_url: str,
        *,
        contact_name: str = "",
        contact_role: str = "",
        contact_url: str = "",
        channel: str = "linkedin_message",
        stage: str = "initial",
        next_follow_up: str | None = None,
        notes: str = "",
    ) -> dict:
        """Create a referral/outreach thread for a tracked job."""
        if stage not in OUTREACH_STAGES:
            raise ValueError(
                f"Invalid outreach stage. Choose one of: {', '.join(OUTREACH_STAGES)}"
            )
        job = self.get_job(job_url)
        if job is None:
            raise ValueError("Add the job to the tracker before creating outreach.")

        outreach_id = str(uuid4())
        created_at = utc_now()
        due = next_follow_up or datetime.now().date().isoformat()
        with self._connection() as connection:
            connection.execute(
                """INSERT INTO outreach_contacts (
                        outreach_id, identity_key, contact_name, contact_role,
                        contact_url, channel, stage, status, created_at,
                        next_follow_up, notes
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, 'active', ?, ?, ?)""",
                (
                    outreach_id, job["identity_key"], contact_name.strip(),
                    contact_role.strip(), contact_url.strip(), channel, stage,
                    created_at, due, notes,
                ),
            )
        return self.get_outreach(outreach_id)

    def get_outreach(self, outreach_id: str) -> dict | None:
        with self._connection() as connection:
            row = connection.execute(
                """SELECT o.*, j.company, j.title, j.job_url, j.location
                   FROM outreach_contacts o
                   JOIN jobs j ON j.identity_key = o.identity_key
                   WHERE o.outreach_id = ?""",
                (str(outreach_id),),
            ).fetchone()
        return dict(row) if row else None

    def list_outreach(
        self,
        status: str | None = None,
        limit: int = 100,
    ) -> list[dict]:
        query = """SELECT o.*, j.company, j.title, j.job_url, j.location
                   FROM outreach_contacts o
                   JOIN jobs j ON j.identity_key = o.identity_key"""
        params = []
        if status:
            if status not in OUTREACH_STATUSES:
                raise ValueError(f"Invalid outreach status: {status}")
            query += " WHERE o.status = ?"
            params.append(status)
        query += """ ORDER BY CASE o.status
                        WHEN 'active' THEN 0
                        WHEN 'paused' THEN 1
                        WHEN 'replied' THEN 2
                        ELSE 3
                    END, COALESCE(o.next_follow_up, '9999-12-31'),
                    o.created_at DESC
                    LIMIT ?"""
        params.append(max(1, min(int(limit), 1000)))
        with self._connection() as connection:
            rows = connection.execute(query, params).fetchall()
        return [dict(row) for row in rows]

    def due_outreach(self, days: int = 7, on_date: str | None = None) -> list[dict]:
        """Active outreach due on or before today + ``days``."""
        base = datetime.fromisoformat(on_date) if on_date else datetime.now()
        end_date = (base.date() + timedelta(days=max(0, int(days)))).isoformat()
        with self._connection() as connection:
            rows = connection.execute(
                """SELECT o.*, j.company, j.title, j.job_url, j.location
                   FROM outreach_contacts o
                   JOIN jobs j ON j.identity_key = o.identity_key
                   WHERE o.status = 'active'
                     AND o.next_follow_up IS NOT NULL
                     AND o.next_follow_up <= ?
                   ORDER BY o.next_follow_up ASC, o.created_at ASC
                   LIMIT 100""",
                (end_date,),
            ).fetchall()
        return [dict(row) for row in rows]

    def record_outreach_sent(
        self,
        outreach_id: str,
        *,
        message: str = "",
        channel: str | None = None,
        sent_at: str | None = None,
    ) -> dict:
        """Log the current stage as sent and schedule the next follow-up."""
        contact = self.get_outreach(outreach_id)
        if contact is None:
            raise ValueError("Outreach contact not found.")
        if contact["status"] != "active":
            raise ValueError("Only active outreach threads can be marked as sent.")

        stage = contact["stage"]
        sent_date = (
            datetime.fromisoformat(sent_at).date()
            if sent_at else datetime.now().date()
        )
        next_stage = OUTREACH_NEXT_STAGE.get(stage)
        with self._connection() as connection:
            connection.execute(
                """INSERT INTO outreach_events (
                        event_id, outreach_id, stage, channel, message, sent_at
                    ) VALUES (?, ?, ?, ?, ?, ?)""",
                (
                    str(uuid4()), outreach_id, stage,
                    channel or contact["channel"], message,
                    sent_date.isoformat(),
                ),
            )
            if next_stage is None:
                connection.execute(
                    """UPDATE outreach_contacts
                       SET status = 'closed', next_follow_up = NULL,
                           stage = 'final'
                       WHERE outreach_id = ?""",
                    (outreach_id,),
                )
            else:
                due = (
                    sent_date + timedelta(days=OUTREACH_FOLLOW_UP_DAYS[stage])
                ).isoformat()
                connection.execute(
                    """UPDATE outreach_contacts
                       SET stage = ?, next_follow_up = ?, status = 'active'
                       WHERE outreach_id = ?""",
                    (next_stage, due, outreach_id),
                )
        return {
            "outreach_id": outreach_id,
            "sent_stage": stage,
            "next_stage": next_stage,
            "next_follow_up": (
                None if next_stage is None else due
            ),
            "status": "closed" if next_stage is None else "active",
        }

    def close_outreach(self, outreach_id: str, status: str = "replied") -> bool:
        if status not in ("replied", "closed", "paused"):
            raise ValueError("Status must be replied, closed or paused.")
        with self._connection() as connection:
            cursor = connection.execute(
                """UPDATE outreach_contacts
                   SET status = ?, next_follow_up = NULL
                   WHERE outreach_id = ?""",
                (status, str(outreach_id)),
            )
        return cursor.rowcount > 0

    def outreach_history(self, outreach_id: str) -> list[dict]:
        with self._connection() as connection:
            rows = connection.execute(
                """SELECT stage, channel, message, sent_at
                   FROM outreach_events
                   WHERE outreach_id = ?
                   ORDER BY sent_at ASC, rowid ASC""",
                (str(outreach_id),),
            ).fetchall()
        return [dict(row) for row in rows]

    def application_events_between(self, start_iso: str, end_iso: str) -> list[dict]:
        """Application status events inside an ISO timestamp window."""
        with self._connection() as connection:
            rows = connection.execute(
                """SELECT e.identity_key, e.status, e.changed_at, e.applied_at,
                          j.company, j.title, j.source, j.job_url
                   FROM application_events e
                   JOIN jobs j ON j.identity_key = e.identity_key
                   WHERE e.changed_at >= ? AND e.changed_at < ?
                   ORDER BY e.changed_at ASC""",
                (start_iso, end_iso),
            ).fetchall()
        return [dict(row) for row in rows]

    def outreach_events_between(self, start_iso: str, end_iso: str) -> list[dict]:
        """Outreach messages sent inside a date window (YYYY-MM-DD bounds)."""
        with self._connection() as connection:
            rows = connection.execute(
                """SELECT o.outreach_id, o.contact_name, o.channel,
                          e.stage, e.sent_at, j.company, j.title
                   FROM outreach_events e
                   JOIN outreach_contacts o ON o.outreach_id = e.outreach_id
                   JOIN jobs j ON j.identity_key = o.identity_key
                   WHERE e.sent_at >= ? AND e.sent_at < ?
                   ORDER BY e.sent_at ASC""",
                (start_iso, end_iso),
            ).fetchall()
        return [dict(row) for row in rows]

    def export_applications_csv(self, output_path: str | Path) -> int:
        rows = self.list_applications(limit=1_000_000)
        output = Path(output_path)
        output.parent.mkdir(parents=True, exist_ok=True)
        if not rows:
            output.write_text("", encoding="utf-8")
            return 0
        fields = [
            "company", "title", "location", "job_url", "application_status",
            "applied_at", "follow_up_date", "applied_via", "application_id",
            "recruiter", "resume_version", "notes", "score", "match_status",
        ]
        with output.open("w", newline="", encoding="utf-8-sig") as file:
            writer = csv.DictWriter(file, fieldnames=fields, extrasaction="ignore")
            writer.writeheader()
            writer.writerows(rows)
        return len(rows)

    def new_matches(self, days: int = 1) -> dict[str, list[dict]]:
        cutoff = (datetime.now(timezone.utc) - timedelta(days=days)).isoformat(
            timespec="seconds"
        )
        with self._connection() as connection:
            rows = connection.execute(
                """
                SELECT * FROM jobs
                WHERE first_seen_at >= ?
                  AND match_status IN ('strong', 'potential')
                  AND application_status = 'not_applied'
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
