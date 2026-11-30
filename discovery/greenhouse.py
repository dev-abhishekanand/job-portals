
import json
import re
import urllib.error
import urllib.request

from discovery.parser import normalize_job


BASE_URL = "https://boards-api.greenhouse.io/v1/boards"


def fetch_jobs(board_token: str, company_name: str = "", timeout: int = 20) -> list[dict]:
    """
    Fetch public jobs from one Greenhouse board.

    No API key is required for this public GET endpoint.
    """

    board_token = str(board_token).strip()

    if not re.fullmatch(r"[A-Za-z0-9_-]+", board_token):
        raise ValueError("Invalid Greenhouse board token.")

    url = f"{BASE_URL}/{board_token}/jobs?content=true"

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
            f"Greenhouse returned HTTP {error.code} for board '{board_token}'."
        ) from error

    except urllib.error.URLError as error:
        raise RuntimeError(
            f"Could not connect to Greenhouse: {error.reason}"
        ) from error

    except json.JSONDecodeError as error:
        raise RuntimeError("Greenhouse returned invalid JSON.") from error

    raw_jobs = payload.get("jobs")

    if not isinstance(raw_jobs, list):
        raise ValueError("Unexpected Greenhouse response: 'jobs' must be a list.")

    normalized_jobs = []

    for raw_job in raw_jobs:
        if not isinstance(raw_job, dict):
            continue

        location_data = raw_job.get("location") or {}

        if not isinstance(location_data, dict):
            location_data = {}

        job = normalize_job({
            "source_id": raw_job.get("id"),
            "company": company_name,
            "title": raw_job.get("title"),
            "description": raw_job.get("content", ""),
            "location": location_data.get("name", ""),
            "job_url": raw_job.get("absolute_url", ""),
            "published_at": raw_job.get("created_at") or raw_job.get("published_at") or "",
            "source": "Greenhouse"
        })

        normalized_jobs.append(job)

    return normalized_jobs
