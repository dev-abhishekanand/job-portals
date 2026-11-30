"""Atlassian's public employer-owned careers listings feed."""
import json
import urllib.error
import urllib.request
from urllib.parse import urlsplit

from discovery.parser import normalize_job


LISTINGS_URL = "https://www.atlassian.com/endpoint/careers/listings"


def _safe_posting_url(job):
    portal = job.get("portalJobPost") or {}
    for raw in (portal.get("portalUrl"), job.get("applyUrl")):
        if not isinstance(raw, str) or not raw.strip():
            continue
        parts = urlsplit(raw.strip())
        if parts.scheme in ("http", "https") and parts.netloc:
            return raw.strip()
    return ""


def fetch_jobs(career_url="", company_name="Atlassian", timeout=20):
    """Fetch the public JSON array used by Atlassian's own careers page."""
    if career_url:
        parts = urlsplit(str(career_url).strip())
        if parts.scheme != "https" or parts.hostname not in (
            "www.atlassian.com", "atlassian.com"
        ):
            raise ValueError("Atlassian career URL must use the official atlassian.com host.")

    request = urllib.request.Request(
        LISTINGS_URL,
        headers={
            "User-Agent": "MyJobDiscovery/1.0 (+public-career-page-discovery)",
            "Accept": "application/json",
        },
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as error:
        raise RuntimeError(f"Atlassian careers feed returned HTTP {error.code}.") from error
    except urllib.error.URLError as error:
        raise RuntimeError(f"Could not connect to Atlassian careers: {error.reason}") from error
    except json.JSONDecodeError as error:
        raise RuntimeError("Atlassian careers feed returned invalid JSON.") from error

    if not isinstance(payload, list):
        raise ValueError("Unexpected Atlassian careers response: expected a JSON array.")

    jobs = []
    for raw in payload:
        if not isinstance(raw, dict):
            continue
        title = raw.get("title")
        job_url = _safe_posting_url(raw)
        if not isinstance(title, str) or not title.strip() or not job_url:
            continue
        locations = raw.get("locations") or []
        if not isinstance(locations, list):
            locations = [locations]
        location = "; ".join(
            " ".join(str(item).split()) for item in locations if item
        )
        job = normalize_job({
            "source_id": raw.get("id"),
            "company": company_name,
            "title": title.strip(),
            "description": raw.get("description") or raw.get("jobDescription") or "",
            "location": location,
            "job_url": job_url,
            "source": "Atlassian",
        })
        jobs.append(job)
    return jobs


def verify_company(career_url=""):
    jobs = fetch_jobs(career_url)
    if not jobs:
        raise RuntimeError("Atlassian careers feed returned no usable postings.")
    return len(jobs)
