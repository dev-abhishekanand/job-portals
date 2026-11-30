"""Strict publication-date freshness rules shared by discovery and shortlist."""

from datetime import date, datetime


MAX_JOB_AGE_DAYS = 7


def parse_publication_date(value):
    """Parse a source-provided publication date; never substitute discovery time."""
    if value is None or value == "":
        return None
    if isinstance(value, (int, float)):
        # Support common epoch timestamps from ATS APIs (seconds or milliseconds).
        timestamp = float(value)
        if timestamp > 10_000_000_000:
            timestamp /= 1000
        try:
            return datetime.fromtimestamp(timestamp).date()
        except (OverflowError, OSError, ValueError):
            return None
    text = str(value).strip()
    if not text:
        return None
    try:
        return datetime.fromisoformat(text.replace("Z", "+00:00")).date()
    except ValueError:
        try:
            return date.fromisoformat(text[:10])
        except ValueError:
            return None


def is_job_fresh(job, *, today=None, max_age_days=MAX_JOB_AGE_DAYS):
    """True only when a real source publication date is from today through 7 days ago."""
    today = today or date.today()
    published = parse_publication_date(job.get("published_at"))
    if published is None:
        return False
    age_days = (today - published).days
    return 0 <= age_days <= max_age_days


def filter_fresh_jobs(jobs, *, today=None, max_age_days=MAX_JOB_AGE_DAYS):
    """Return (fresh_jobs, excluded_count); missing/invalid dates are excluded."""
    fresh = [
        job for job in jobs
        if is_job_fresh(job, today=today, max_age_days=max_age_days)
    ]
    return fresh, len(jobs) - len(fresh)
