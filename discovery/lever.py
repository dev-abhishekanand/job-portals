
import json
import re
import urllib.error
import urllib.request

from discovery.parser import normalize_job


BASE_URL = "https://api.lever.co/v0/postings"


def _flatten_description(value) -> str:
    """Extract readable text from Lever's string or nested section values."""
    if isinstance(value, str):
        return value
    if isinstance(value, (int, float)):
        return str(value)
    if isinstance(value, list):
        return " ".join(
            text for text in (_flatten_description(item) for item in value)
            if text
        )
    if isinstance(value, dict):
        parts = []
        for key in ("text", "content", "description", "title", "value"):
            if key in value:
                text = _flatten_description(value[key])
                if text:
                    parts.append(text)
        return " ".join(parts)
    return ""


def normalize_workplace_type(value: str) -> str:
    """Convert Lever workplace labels to the project's standard labels."""
    workplace = str(value or "").strip().lower()

    mapping = {
        "remote": "Remote",
        "hybrid": "Hybrid",
        "on-site": "Onsite",
        "onsite": "Onsite",
        "on site": "Onsite",
        "unspecified": ""
    }

    return mapping.get(workplace, "")



def fetch_jobs(
    site: str,
    company_name: str = "",
    timeout: int = 20
) -> list[dict]:
    """
    Fetch publicly published jobs from a Lever company site.
    Uses Lever's public Postings API. No authentication is required.
    """

    site = str(site).strip()

    if not re.fullmatch(r"[A-Za-z0-9_-]+", site):
        raise ValueError("Invalid Lever site identifier.")

    url = f"{BASE_URL}/{site}?mode=json"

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
            f"Lever returned HTTP {error.code} for site '{site}'."
        ) from error

    except urllib.error.URLError as error:
        raise RuntimeError(
            f"Could not connect to Lever: {error.reason}"
        ) from error

    except json.JSONDecodeError as error:
        raise RuntimeError("Lever returned invalid JSON.") from error

    if not isinstance(payload, list):
        raise ValueError(
            "Unexpected Lever response: expected a list of job postings."
        )

    normalized_jobs = []

    for raw_job in payload:
        if not isinstance(raw_job, dict):
            continue

        categories = raw_job.get("categories") or {}

        if not isinstance(categories, dict):
            categories = {}

        location = categories.get("location") or ""

        if not location:
            all_locations = categories.get("allLocations") or []

            if isinstance(all_locations, list):
                location = ", ".join(
                    str(item)
                    for item in all_locations
                    if item
                )

        # Main job description
        description_parts = []

        main_description = (
            raw_job.get("descriptionPlain")
            or raw_job.get("descriptionBodyPlain")
            or raw_job.get("description")
            or raw_job.get("descriptionBody")
            or ""
        )

        if main_description:
            description_parts.append(str(main_description))

        # Additional job information
        additional = (
            raw_job.get("additionalPlain")
            or raw_job.get("additional")
            or ""
        )

        if additional:
            description_parts.append(_flatten_description(additional))

        # Requirements and responsibilities
        for section in raw_job.get("lists") or []:
            if not isinstance(section, dict):
                continue

            heading = _flatten_description(section.get("text") or "")
            content = _flatten_description(section.get("content") or "")

            if heading:
                description_parts.append(heading)

            if content:
                description_parts.append(content)

        description = " ".join(description_parts)

        workplace_type = normalize_workplace_type(
            raw_job.get("workplaceType", "")
        )

        job = normalize_job({
            "source_id": raw_job.get("id"),
            "company": company_name,
            "title": raw_job.get("text", ""),
            "description": description,
            "location": location,
            "workplace_type": workplace_type,
            "employment_type": categories.get("commitment", ""),
            "job_url": (
                raw_job.get("hostedUrl")
                or raw_job.get("applyUrl")
                or ""
            ),
            "published_at": raw_job.get("createdAt", ""),
            "source": "Lever"
        })

        normalized_jobs.append(job)

    return normalized_jobs

