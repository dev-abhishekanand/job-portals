"""Amazon's public employer-owned careers search feed.

Endpoint observations are documented in docs/DISCOVERY_EXPANSION.md.
This is an unauthenticated public GET feed; it is not an employer ATS API.
"""
import json
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime
from urllib.parse import urlsplit

from discovery.parser import normalize_job


SEARCH_URL = "https://www.amazon.jobs/en/search.json"
PAGE_SIZE = 100
REQUEST_DELAY_SECONDS = 0.2


def _parse_date(value):
    value = str(value or "").strip()
    for pattern in ("%B %d, %Y", "%Y-%m-%d"):
        try:
            return datetime.strptime(value, pattern).date().isoformat()
        except ValueError:
            pass
    return ""


def _safe_job_url(job_path):
    if not isinstance(job_path, str) or not job_path.startswith("/"):
        return ""
    if job_path.startswith("//") or "\\" in job_path:
        return ""
    url = urllib.parse.urljoin("https://www.amazon.jobs/", job_path)
    parts = urlsplit(url)
    if parts.scheme != "https" or parts.hostname != "www.amazon.jobs":
        return ""
    return url


def _request_page(offset, timeout):
    params = [
        ("offset", str(offset)),
        ("result_limit", str(PAGE_SIZE)),
        ("sort", "recent"),
        ("normalized_country_code[]", "IND"),
    ]
    url = f"{SEARCH_URL}?{urllib.parse.urlencode(params)}"
    request = urllib.request.Request(
        url,
        headers={
            "User-Agent": "MyJobDiscovery/1.0 (+public-career-page-discovery)",
            "Accept": "application/json",
        },
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as error:
        raise RuntimeError(f"Amazon Jobs returned HTTP {error.code}.") from error
    except urllib.error.URLError as error:
        raise RuntimeError(f"Could not connect to Amazon Jobs: {error.reason}") from error
    except json.JSONDecodeError as error:
        raise RuntimeError("Amazon Jobs returned invalid JSON.") from error

    if not isinstance(payload, dict):
        raise ValueError("Unexpected Amazon Jobs response: expected an object.")
    if payload.get("error"):
        raise RuntimeError(f"Amazon Jobs API error: {payload['error']}")
    jobs = payload.get("jobs")
    if jobs is None:
        raise RuntimeError("Amazon Jobs returned no jobs list; pagination may be capped.")
    if not isinstance(jobs, list):
        raise ValueError("Unexpected Amazon Jobs response: 'jobs' must be a list.")
    return jobs, int(payload.get("hits") or 0)


def fetch_jobs(career_url="", company_name="Amazon", timeout=20,
               max_pages=100):
    """Fetch India-based Amazon jobs, newest first, up to the public API cap."""
    if max_pages < 1:
        raise ValueError("max_pages must be at least 1.")

    normalized = {}
    for page in range(max_pages):
        if page:
            time.sleep(REQUEST_DELAY_SECONDS)
        rows, total = _request_page(page * PAGE_SIZE, timeout)
        for raw in rows:
            if not isinstance(raw, dict) or not raw.get("title"):
                continue
            job_url = _safe_job_url(raw.get("job_path"))
            if not job_url:
                continue
            description_parts = [
                raw.get("description"),
                raw.get("basic_qualifications"),
                raw.get("preferred_qualifications"),
            ]
            description = "\n".join(
                str(part) for part in description_parts if part
            )
            job = normalize_job({
                "source_id": raw.get("id_icims") or raw.get("id"),
                "company": company_name or raw.get("company_name") or "Amazon",
                "title": raw.get("title"),
                "description": description,
                "location": raw.get("normalized_location") or raw.get("location") or "",
                "employment_type": raw.get("employee_class") or raw.get("schedule_type") or "",
                "job_url": job_url,
                "published_at": _parse_date(raw.get("posted_date")),
                "source": "Amazon",
            })
            normalized[job["job_url"]] = job

        if not rows or len(rows) < PAGE_SIZE or (
            total and (page + 1) * PAGE_SIZE >= total
        ):
            break

    return list(normalized.values())


def verify_company(career_url=""):
    jobs = fetch_jobs(career_url)
    if not jobs:
        raise RuntimeError("Amazon Jobs returned no India postings.")
    return len(jobs)
