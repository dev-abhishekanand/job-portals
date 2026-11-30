"""Public Workday CXS career-site connector."""
import json
import re
import urllib.error
import urllib.parse
import urllib.request
from urllib.parse import urlsplit

from discovery.parser import normalize_job


def _site_config(career_url: str):
    parsed = urlsplit(str(career_url or "").strip())
    if parsed.scheme not in ("http", "https") or not parsed.hostname:
        raise ValueError("Workday board_slug must be a complete careers URL.")
    host = parsed.hostname
    match = re.fullmatch(r"([A-Za-z0-9-]+)\.wd\d+\.myworkdayjobs\.com", host, re.I)
    if not match:
        raise ValueError("Unsupported Workday host. Expected tenant.wdN.myworkdayjobs.com.")
    tenant = match.group(1)
    segments = [segment for segment in parsed.path.split("/") if segment]
    if segments and re.fullmatch(r"[a-z]{2}-[A-Z]{2}", segments[0]):
        segments = segments[1:]
    if not segments or not re.fullmatch(r"[A-Za-z0-9_-]+", segments[0]):
        raise ValueError("Could not determine Workday career-site name from URL.")
    site = segments[0]
    base = f"https://{host}/wday/cxs/{tenant}/{site}"
    return tenant, site, base, f"https://{host}{parsed.path.rstrip('/')}"


def _request_json(url: str, method="GET", body=None, timeout=25):
    data = None if body is None else json.dumps(body).encode("utf-8")
    request = urllib.request.Request(
        url,
        data=data,
        method=method,
        headers={
            "User-Agent": "MyJobDiscovery/1.0",
            "Accept": "application/json",
            "Content-Type": "application/json",
        },
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as error:
        raise RuntimeError(f"Workday returned HTTP {error.code}.") from error
    except urllib.error.URLError as error:
        raise RuntimeError(f"Could not connect to Workday: {error.reason}") from error
    except json.JSONDecodeError as error:
        raise RuntimeError("Workday returned invalid JSON.") from error


def _location_text(info):
    parts = []
    location = info.get("location")
    if isinstance(location, dict):
        location = location.get("descriptor") or location.get("name") or ""
    if location:
        parts.append(str(location))
    additional = info.get("additionalLocations") or []
    if isinstance(additional, list):
        for item in additional:
            if isinstance(item, dict):
                item = item.get("descriptor") or item.get("name") or ""
            if item and str(item) not in parts:
                parts.append(str(item))
    return ", ".join(parts)


def fetch_jobs(career_url: str, company_name: str = "", timeout: int = 25,
               page_size: int = 20) -> list[dict]:
    """Fetch published postings from a public Workday career site."""
    if not 1 <= int(page_size) <= 20:
        raise ValueError("Workday page_size must be between 1 and 20.")
    _, site, base, public_base = _site_config(career_url)
    all_postings = []
    offset = 0
    total = None
    while total is None or offset < total:
        payload = _request_json(
            f"{base}/jobs",
            method="POST",
            body={"limit": page_size, "offset": offset, "searchText": "", "appliedFacets": {}},
            timeout=timeout,
        )
        if not isinstance(payload, dict) or not isinstance(payload.get("jobPostings"), list):
            raise ValueError("Unexpected Workday response: jobPostings must be a list.")
        page = payload["jobPostings"]
        all_postings.extend(item for item in page if isinstance(item, dict))
        if total is None:
            total = int(payload.get("total", len(all_postings)))
        if not page or len(page) < page_size:
            break
        offset += len(page)

    normalized = []
    for posting in all_postings:
        external_path = str(posting.get("externalPath") or "")
        if not external_path.startswith("/"):
            continue
        detail_url = f"{base}{external_path}"
        details = _request_json(detail_url, method="GET", timeout=timeout)
        info = details.get("jobPostingInfo") if isinstance(details, dict) else None
        if not isinstance(info, dict):
            continue
        title = info.get("title") or posting.get("title") or ""
        job_url = info.get("externalUrl") or f"{public_base}{external_path}"
        normalized.append(normalize_job({
            "source_id": info.get("jobReqId") or external_path,
            "company": company_name,
            "title": title,
            "description": info.get("jobDescription") or "",
            "location": _location_text(info) or posting.get("locationsText", ""),
            "workplace_type": "",
            "employment_type": info.get("timeType") or "",
            "job_url": job_url,
            "published_at": posting.get("postedOn") or info.get("startDate") or "",
            "source": "Workday",
        }))
    return normalized


def verify_company(career_url: str, timeout: int = 25) -> int:
    """Check that a Workday board responds with a valid public postings payload."""
    _, _, base, _ = _site_config(career_url)
    payload = _request_json(
        f"{base}/jobs",
        method="POST",
        body={"limit": 1, "offset": 0, "searchText": "", "appliedFacets": {}},
        timeout=timeout,
    )
    if not isinstance(payload, dict) or not isinstance(payload.get("jobPostings"), list):
        raise ValueError("Unexpected Workday board response.")
    return int(payload.get("total", len(payload["jobPostings"])))
