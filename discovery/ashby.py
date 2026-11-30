import json
import re
import urllib.error
import urllib.request

from discovery.parser import normalize_job


BASE_URL = "https://api.ashbyhq.com/posting-api/job-board"


def normalize_workplace_type(value, is_remote=False):
    """Normalize Ashby workplace metadata."""
    workplace = str(value or "").strip().lower()

    # Ashby sets isRemote=true for both Remote and Hybrid; the explicit
    # workplaceType must take precedence to avoid misclassifying Hybrid.
    if workplace == "hybrid":
        return "Hybrid"
    if workplace == "remote" or is_remote:
        return "Remote"
    if workplace in ("onsite", "on-site", "on site"):
        return "Onsite"
    return ""


def _location_text(raw_job):
    location = raw_job.get("location") or raw_job.get("locationName") or ""
    if isinstance(location, dict):
        location = location.get("name") or location.get("locationName") or ""

    locations = [str(location).strip()] if location else []
    secondary = raw_job.get("secondaryLocations") or []

    if isinstance(secondary, list):
        for item in secondary:
            if isinstance(item, dict):
                item = item.get("location") or item.get("name") or ""
            if item and str(item).strip() not in locations:
                locations.append(str(item).strip())

    return ", ".join(locations)


def fetch_jobs(board_name, company_name="", timeout=20):
    """
    Fetch public jobs from an Ashby job board.

    Uses Ashby's public Posting API; no API key is required.
    """
    board_name = str(board_name or "").strip()

    if not re.fullmatch(r"[A-Za-z0-9_-]+", board_name):
        raise ValueError("Invalid Ashby job board name.")

    url = f"{BASE_URL}/{board_name}"

    request = urllib.request.Request(
        url,
        headers={
            "User-Agent": "MyJobDiscovery/1.0",
            "Accept": "application/json"
        }
    )

    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as error:
        raise RuntimeError(
            f"Ashby returned HTTP {error.code} for board '{board_name}'."
        ) from error
    except urllib.error.URLError as error:
        raise RuntimeError(
            f"Could not connect to Ashby: {error.reason}"
        ) from error
    except json.JSONDecodeError as error:
        raise RuntimeError("Ashby returned invalid JSON.") from error

    raw_jobs = payload.get("jobs") if isinstance(payload, dict) else None
    if not isinstance(raw_jobs, list):
        raise ValueError("Unexpected Ashby response: 'jobs' must be a list.")

    normalized_jobs = []

    for raw_job in raw_jobs:
        if not isinstance(raw_job, dict):
            continue

        # Ashby's public board may expose unlisted direct-link postings;
        # keep the discovery feed limited to jobs shown on the public board.
        if raw_job.get("isListed") is False:
            continue

        description = (
            raw_job.get("descriptionPlain")
            or raw_job.get("descriptionHtml")
            or raw_job.get("description")
            or ""
        )

        workplace = normalize_workplace_type(
            raw_job.get("workplaceType"),
            raw_job.get("isRemote", False)
        )

        job = normalize_job({
            "source_id": raw_job.get("id"),
            "company": company_name,
            "title": raw_job.get("title") or raw_job.get("name") or "",
            "description": description,
            "location": _location_text(raw_job),
            "workplace_type": workplace,
            "employment_type": raw_job.get("employmentType") or "",
            "job_url": (
                raw_job.get("jobUrl")
                or raw_job.get("applyUrl")
                or ""
            ),
            "published_at": raw_job.get("publishedAt") or "",
            "source": "Ashby"
        })
        normalized_jobs.append(job)

    return normalized_jobs
