"""Pure parsing/screening helpers for portal job cards."""

from __future__ import annotations

import hashlib
import re
from datetime import date
from urllib.parse import urlsplit

from discovery.deduplicator import normalize_url
from discovery.fingerprint import job_fingerprint
from matching.region import is_job_in_region
from matching.scorer import contains_phrase, normalize

from .guards import flatten

PORTAL_SOURCES = {"naukri": "Naukri", "linkedin": "LinkedIn"}


def first_value(card: dict, *keys: str) -> str:
    """Return the first non-empty string value from *keys*."""
    for key in keys:
        value = card.get(key)
        if value is None:
            continue
        text = str(value).strip()
        if text:
            return text
    return ""


def parse_age_days(text: str | None) -> float | None:
    """Parse a portal 'posted' label into an approximate age in days."""
    value = flatten(text)
    if not value:
        return None
    if "just now" in value or "today" in value or "few hours" in value:
        return 0.0

    iso_match = re.match(r"(\d{4})[-/ ](\d{1,2})[-/ ](\d{1,2})", value)
    if iso_match:
        try:
            posted = date(
                int(iso_match.group(1)),
                int(iso_match.group(2)),
                int(iso_match.group(3)),
            )
            return float((date.today() - posted).days)
        except ValueError:
            pass

    patterns = (
        (r"(\d+(?:\.\d+)?)\s*(?:days?|d)\b", 1.0),
        (r"(\d+(?:\.\d+)?)\s*(?:hours?|hrs?|h)\b", 1.0 / 24.0),
        (r"(\d+(?:\.\d+)?)\s*(?:weeks?|w)\b", 7.0),
        (r"(\d+(?:\.\d+)?)\s*(?:months?|mo)\b", 30.0),
    )
    for pattern, multiplier in patterns:
        match = re.search(pattern, value)
        if match:
            return float(match.group(1)) * multiplier
    return None


def normalize_job(card: dict, portal: str) -> dict | None:
    """Convert one browser-extracted card into a tracker-compatible job dict."""
    if portal not in PORTAL_SOURCES:
        raise ValueError(f"Unknown portal: {portal}")

    title = first_value(card, "title", "job_title", "text")
    url = first_value(card, "url", "job_url", "href", "link")
    if not title or not url:
        return None

    canonical_url = normalize_url(url)
    location = first_value(card, "location", "locations", "job_location")
    posted_text = first_value(card, "posted", "posted_text", "datetime", "time")
    source_id = first_value(card, "source_id", "id")
    if not source_id:
        source_id = hashlib.sha1(canonical_url.encode("utf-8")).hexdigest()[:16]

    job = {
        "source": PORTAL_SOURCES[portal],
        "source_id": source_id,
        "company": first_value(card, "company", "company_name", "subtitle"),
        "title": title,
        "location": location,
        "job_url": canonical_url,
        "posted_text": posted_text,
        "age_days": parse_age_days(posted_text),
        "apply_label": first_value(card, "apply_label", "button_text"),
        "easy_apply": card.get("easy_apply"),
    }
    job["fingerprint"] = job_fingerprint(job) or canonical_url
    return job


def job_key(job: dict) -> str:
    """Stable key for deduplicating attempts across reposts."""
    return str(job.get("fingerprint") or normalize_url(job.get("job_url") or ""))


def is_direct_apply(job: dict, portal: str, *, easy_apply_only: bool = False) -> bool:
    """Only keep applications that happen on the portal itself."""
    label = flatten(job.get("apply_label"))
    if portal == "naukri":
        if any(term in label for term in ("company site", "company website", "external")):
            return False
        return not label or "apply" in label
    if easy_apply_only and job.get("easy_apply") is False:
        return False
    if label and not any(term in label for term in ("apply", "easy apply")):
        return False
    return True


def is_relevant_title(job: dict, matching_profile: dict) -> bool:
    """Require an explicit title/skill match before applying."""
    title = normalize(job.get("title") or "")
    if not title:
        return False
    terms = [
        *(matching_profile.get("target_roles") or []),
        *(matching_profile.get("skills") or [])[:8],
    ]
    return any(contains_phrase(title, term) for term in terms if term)


def is_age_eligible(
    job: dict,
    config: dict,
    *,
    require_known_age: bool = False,
) -> bool:
    """Apply configured minimum/maximum posting age filters."""
    age = job.get("age_days")
    if age is None:
        return not require_known_age

    try:
        maximum = float(config.get("max_posted_age_days") or 0)
    except (TypeError, ValueError):
        maximum = 0.0
    try:
        minimum = float(config.get("min_posted_age_days") or 0)
    except (TypeError, ValueError):
        minimum = 0.0
    return minimum <= float(age) <= maximum


def screen_job(
    job: dict,
    config: dict,
    matching_profile: dict,
    portal: str,
) -> tuple[bool, str]:
    """Return ``(eligible, reason)`` for one discovered job."""
    if not is_direct_apply(
        job,
        portal,
        easy_apply_only=bool(config.get("easy_apply_only")),
    ):
        return False, "not a direct portal application"

    if not is_job_in_region(
        job,
        country=str(matching_profile.get("country") or "India"),
        allow_unknown=False,
    ):
        return False, "location outside India / subcontinent"

    if config.get("require_title_match", True) and not is_relevant_title(
        job, matching_profile
    ):
        return False, "title does not match target roles or skills"

    if not is_age_eligible(
        job,
        config,
        require_known_age=bool(config.get("require_known_age")),
    ):
        return False, "posting age outside configured window"

    return True, "eligible"


def canonical_host(url: str) -> str:
    """Return a lower-case hostname for allow-list checks."""
    try:
        return urlsplit(str(url)).netloc.lower()
    except ValueError:
        return ""
