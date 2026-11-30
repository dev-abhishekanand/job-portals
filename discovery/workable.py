"""Public Workable careers-widget connector (best-effort, no credentials)."""
import json
import re
import urllib.error
import urllib.request

from discovery.parser import normalize_job


BASE_URL = "https://apply.workable.com/api/v1/widget/accounts"


def fetch_jobs(account_slug: str, company_name: str = "", timeout: int = 20) -> list[dict]:
    slug = str(account_slug or "").strip()
    if not re.fullmatch(r"[A-Za-z0-9_-]+", slug):
        raise ValueError("Invalid Workable account slug.")

    url = f"{BASE_URL}/{slug}?details=true"
    request = urllib.request.Request(
        url,
        headers={
            "User-Agent": "MyJobDiscovery/1.0",
            "Accept": "application/json",
        },
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as error:
        raise RuntimeError(f"Workable returned HTTP {error.code} for account '{slug}'.") from error
    except urllib.error.URLError as error:
        raise RuntimeError(f"Could not connect to Workable: {error.reason}") from error
    except json.JSONDecodeError as error:
        raise RuntimeError("Workable returned invalid JSON.") from error

    if not isinstance(payload, dict) or not isinstance(payload.get("jobs"), list):
        raise ValueError("Unexpected Workable response: 'jobs' must be a list.")

    normalized = []
    for raw in payload["jobs"]:
        if not isinstance(raw, dict):
            continue
        locations = raw.get("locations") or []
        location_parts = []
        for item in locations:
            if isinstance(item, dict):
                text = ", ".join(
                    str(item.get(key)).strip()
                    for key in ("city", "state", "country")
                    if item.get(key)
                )
                if text and text not in location_parts:
                    location_parts.append(text)
        if not location_parts:
            location = ", ".join(
                str(raw.get(key)).strip()
                for key in ("city", "state", "country")
                if raw.get(key)
            )
        else:
            location = ", ".join(location_parts)

        workplace = "Remote" if raw.get("telecommuting") else ""
        job_url = raw.get("application_url") or raw.get("url") or ""
        normalized.append(normalize_job({
            "source_id": raw.get("shortcode") or raw.get("id"),
            "company": company_name or payload.get("name", ""),
            "title": raw.get("title") or "",
            "description": raw.get("description") or "",
            "location": location,
            "workplace_type": workplace,
            "employment_type": raw.get("employment_type") or "",
            "job_url": job_url,
            "published_at": raw.get("published_on") or "",
            "source": "Workable",
        }))
    return normalized
