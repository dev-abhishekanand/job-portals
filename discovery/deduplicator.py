from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from discovery.fingerprint import job_fingerprint
from matching.region import is_job_in_region


# Query parameters that only track where a click came from.  Keeping them
# makes the same job look like a new posting after every scan.
TRACKING_PARAMS = {
    "utm_source", "utm_medium", "utm_campaign", "utm_term", "utm_content",
    "utm_id", "gh_src", "lever-source", "lever-origin", "ref", "referrer",
    "referer", "source", "src", "trk", "trackingid", "tracking_id",
    "campaign", "mc_cid", "mc_eid", "fbclid", "gclid",
}


def normalize_url(url: str) -> str:
    """Normalize a URL and drop click-tracking parameters."""

    if not url:
        return ""

    try:
        parts = urlsplit(str(url).strip())

        if not parts.scheme or not parts.netloc:
            return str(url).strip()

        path = parts.path.rstrip("/")
        query_pairs = [
            (key, value)
            for key, value in parse_qsl(parts.query, keep_blank_values=True)
            if key.casefold() not in TRACKING_PARAMS
        ]
        query = urlencode(sorted(query_pairs))

        return urlunsplit((
            parts.scheme.lower(),
            parts.netloc.lower(),
            path,
            query,
            ""
        ))

    except ValueError:
        return str(url).strip()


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

    Two jobs are duplicates when they share a canonical identity (source id or
    URL) or a company + title + primary-location fingerprint.  Jobs without a
    reliable identity are retained unchanged.
    """

    unique_jobs = []
    seen_identities = set()
    seen_fingerprints = {}  # fingerprint -> (index, source)

    for job in jobs:
        identity = get_job_identity(job)

        if identity is None:
            unique_jobs.append(job)
            continue

        fingerprint = job_fingerprint(job)
        source = str(job.get("source") or "").strip().lower()

        # Fingerprints collapse the same role across different boards.  Two
        # requisitions on the same board keep their own source ids because a
        # company can legitimately open several identical-titled positions.
        if fingerprint and fingerprint in seen_fingerprints:
            index, first_source = seen_fingerprints[fingerprint]
            if first_source != source:
                # Keep an India-eligible copy over a foreign copy of the same
                # role; the region gate runs after deduplication.
                kept = unique_jobs[index]
                if not is_job_in_region(kept) and is_job_in_region(job):
                    seen_identities.discard(get_job_identity(kept))
                    seen_identities.add(identity)
                    unique_jobs[index] = job
                    seen_fingerprints[fingerprint] = (index, source)
                continue

        if identity in seen_identities:
            continue

        seen_identities.add(identity)
        if fingerprint:
            seen_fingerprints.setdefault(fingerprint, (len(unique_jobs), source))
        unique_jobs.append(job)

    return unique_jobs
