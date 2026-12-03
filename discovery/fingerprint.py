"""Stable company/title/location fingerprints used to collapse reposts.

ATS boards frequently expose the same role under a new source id or a new
application URL.  An identity key alone therefore cannot stop an already
applied job from reappearing.  A normalized fingerprint gives the tracker a
second key so application status can be carried across those variants.
"""

from __future__ import annotations

import re

_REMOTE_MARKERS = {
    "remote", "work from home", "wfh", "work from anywhere", "wfa",
    "anywhere", "worldwide", "world wide", "global", "distributed",
}


def _normalize(value) -> str:
    if not value:
        return ""
    return re.sub(r"[^a-z0-9]+", " ", str(value).lower()).strip()


def _primary_location(value) -> str:
    """Reduce a multi-part location to its most stable primary segment."""
    raw = str(value or "").strip().lower()
    if not raw:
        return ""
    normalized = _normalize(raw)
    if any(marker in normalized for marker in _REMOTE_MARKERS):
        return "remote"
    # Split before normalizing so commas and slashes still act as separators.
    segment = re.split(r"\s*[,;/|]\s*|\s+-\s+", raw, maxsplit=1)[0]
    return _normalize(segment)


def job_fingerprint(job: dict) -> str | None:
    """Return a stable fingerprint for company + title + primary location."""
    company = _normalize(job.get("company") if isinstance(job, dict) else "")
    title = _normalize(job.get("title") if isinstance(job, dict) else "")
    if not company or not title:
        return None
    location = _primary_location(job.get("location") if isinstance(job, dict) else "")
    return f"{company}|{title}|{location}"
