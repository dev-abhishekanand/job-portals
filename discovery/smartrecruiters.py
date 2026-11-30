"""Public SmartRecruiters Posting API connector."""
import json
import re
import time
import urllib.error
import urllib.parse
import urllib.request

from discovery.parser import normalize_job


BASE_URL = "https://api.smartrecruiters.com/v1/companies"


def _request_json(url: str, timeout: int):
    request = urllib.request.Request(
        url,
        headers={
            "User-Agent": "MyJobDiscovery/1.0",
            "Accept": "application/json",
        },
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as error:
        raise RuntimeError(f"SmartRecruiters returned HTTP {error.code}.") from error
    except urllib.error.URLError as error:
        raise RuntimeError(f"Could not connect to SmartRecruiters: {error.reason}") from error
    except json.JSONDecodeError as error:
        raise RuntimeError("SmartRecruiters returned invalid JSON.") from error


def _text(value):
    if isinstance(value, dict):
        return str(value.get("label") or value.get("name") or value.get("text") or "")
    return str(value or "")


def _location(value):
    if not isinstance(value, dict):
        return ""
    parts = [value.get("city"), value.get("region"), value.get("country")]
    return ", ".join(str(part).strip() for part in parts if part)


def _description(details):
    job_ad = details.get("jobAd") or {}
    sections = job_ad.get("sections") or {}
    if not isinstance(sections, dict):
        return ""
    parts = []
    for key in ("jobDescription", "qualifications", "additionalInformation"):
        section = sections.get(key) or {}
        if isinstance(section, dict) and section.get("text"):
            parts.append(str(section["text"]))
    return "\n".join(parts)


def fetch_jobs(company_identifier: str, company_name: str = "", timeout: int = 20,
               page_size: int = 100, detail_pause: float = 0.05) -> list[dict]:
    """Fetch every active public posting and its detail text for one SmartRecruiters board."""
    identifier = str(company_identifier or "").strip()
    if not re.fullmatch(r"[A-Za-z0-9_-]+", identifier):
        raise ValueError("Invalid SmartRecruiters company identifier.")
    if not 1 <= int(page_size) <= 100:
        raise ValueError("SmartRecruiters page_size must be between 1 and 100.")

    postings = []
    offset = 0
    total = None
    while total is None or offset < total:
        query = urllib.parse.urlencode({"limit": page_size, "offset": offset})
        url = f"{BASE_URL}/{identifier}/postings?{query}"
        payload = _request_json(url, timeout)
        if not isinstance(payload, dict) or not isinstance(payload.get("content"), list):
            raise ValueError("Unexpected SmartRecruiters response: content must be a list.")
        page = payload["content"]
        postings.extend(item for item in page if isinstance(item, dict))
        total = int(payload.get("totalFound", len(postings)))
        if not page:
            break
        offset += len(page)

    normalized = []
    for index, posting in enumerate(postings):
        posting_id = str(posting.get("id") or "")
        if not posting_id:
            continue
        detail_url = f"{BASE_URL}/{identifier}/postings/{urllib.parse.quote(posting_id)}"
        details = _request_json(detail_url, timeout)
        if not isinstance(details, dict):
            continue
        if details.get("active") is False:
            continue

        apply_url = details.get("applyUrl")
        if not apply_url:
            # SmartRecruiters' candidate-facing job URL is distinct from the API ref.
            apply_url = f"https://jobs.smartrecruiters.com/{identifier}/{posting_id}"

        location = _location(details.get("location") or posting.get("location"))
        location_meta = details.get("location") or {}
        if location_meta.get("hybrid"):
            workplace = "Hybrid"
        elif location_meta.get("remote"):
            workplace = "Remote"
        else:
            workplace = ""
        description = _description(details)
        job = normalize_job({
            "source_id": posting_id,
            "company": company_name or _text(details.get("company")),
            "title": details.get("name") or posting.get("name") or "",
            "description": description,
            "location": location,
            "workplace_type": workplace,
            "employment_type": _text(details.get("typeOfEmployment") or posting.get("typeOfEmployment")),
            "job_url": apply_url,
            "published_at": details.get("releasedDate") or posting.get("releasedDate") or "",
            "source": "SmartRecruiters",
        })
        normalized.append(job)
        if detail_pause and index < len(postings) - 1:
            time.sleep(detail_pause)
    return normalized


def verify_company(company_identifier: str, timeout: int = 20) -> int:
    """Return the number of public postings; raises if the board is invalid/unavailable."""
    identifier = str(company_identifier or "").strip()
    if not re.fullmatch(r"[A-Za-z0-9_-]+", identifier):
        raise ValueError("Invalid SmartRecruiters company identifier.")
    payload = _request_json(
        f"{BASE_URL}/{identifier}/postings?limit=1&offset=0", timeout
    )
    if not isinstance(payload, dict) or not isinstance(payload.get("content"), list):
        raise ValueError("Unexpected SmartRecruiters board response.")
    return int(payload.get("totalFound", len(payload["content"])))
