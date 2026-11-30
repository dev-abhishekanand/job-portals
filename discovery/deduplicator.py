
from urllib.parse import urlsplit, urlunsplit


def normalize_url(url: str) -> str:
    """Normalize a URL without removing potentially meaningful query parameters."""

    if not url:
        return ""

    try:
        parts = urlsplit(url.strip())

        if not parts.scheme or not parts.netloc:
            return url.strip()

        path = parts.path.rstrip("/")

        return urlunsplit((
            parts.scheme.lower(),
            parts.netloc.lower(),
            path,
            parts.query,
            ""
        ))

    except ValueError:
        return url.strip()


def get_job_identity(job: dict):
    """
    Return a reliable identity for a job.

    Priority:
    1. Source + source ID
    2. Canonical job URL
    3. No reliable identity
    """

    source = str(job.get("source") or "").strip().lower()
    source_id = str(job.get("source_id") or "").strip()

    if source and source_id:
        return ("source_id", source, source_id)

    job_url = normalize_url(job.get("job_url") or "")

    if job_url:
        return ("url", job_url)

    return None


def deduplicate_jobs(jobs: list[dict]) -> list[dict]:
    """
    Remove duplicate jobs while preserving their original order.

    Jobs without a reliable identity are retained.
    """

    unique_jobs = []
    seen_identities = set()

    for job in jobs:
        identity = get_job_identity(job)

        if identity is None:
            unique_jobs.append(job)
            continue

        if identity in seen_identities:
            continue

        seen_identities.add(identity)
        unique_jobs.append(job)

    return unique_jobs
