"""Jibe / iCIMS Talent Cloud public careers API connector."""
import json
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from urllib.parse import urlsplit

from discovery.parser import normalize_job


ROBOTS_CRAWL_DELAY_SECONDS = 5


def _get_json(url, timeout):
    request = urllib.request.Request(
        url, headers={"User-Agent": "MyJobDiscovery/1.0", "Accept": "application/json"}
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as error:
        raise RuntimeError(f"Jibe careers returned HTTP {error.code}.") from error
    except urllib.error.URLError as error:
        raise RuntimeError(f"Could not connect to Jibe careers: {error.reason}") from error
    except json.JSONDecodeError as error:
        raise RuntimeError("Jibe careers returned invalid JSON.") from error
    if not isinstance(payload, dict) or not isinstance(payload.get("jobs"), list):
        raise ValueError("Unexpected Jibe response: expected a jobs array.")
    return payload


def _base_url(board_slug):
    value = str(board_slug).strip()
    if not re.fullmatch(r"[A-Za-z0-9.-]+", value) or "." not in value:
        raise ValueError("Jibe board_slug must be the employer's career-site hostname.")
    return f"https://{value}"


def _job_data(row):
    data = row.get("data") if isinstance(row, dict) else None
    return data if isinstance(data, dict) else row if isinstance(row, dict) else {}


def fetch_jobs(board_slug, company_name="", timeout=25, max_pages=10,
               max_jobs=1000, crawl_delay=ROBOTS_CRAWL_DELAY_SECONDS):
    """Read the public Jibe /api/jobs feed, respecting its documented crawl delay."""
    base = _base_url(board_slug)
    jobs = {}
    for page in range(1, max_pages + 1):
        if page > 1:
            time.sleep(max(ROBOTS_CRAWL_DELAY_SECONDS, crawl_delay))
        params = urllib.parse.urlencode({"page": page, "limit": 100})
        payload = _get_json(f"{base}/api/jobs?{params}", timeout)
        rows = payload["jobs"]
        for row in rows:
            data = _job_data(row)
            ident = str(data.get("id") or data.get("job_id") or data.get("requisition_id") or "").strip()
            title = str(data.get("title") or data.get("name") or "").strip()
            url = data.get("url") or data.get("job_url") or data.get("apply_url")
            if not ident and url:
                ident = str(url)
            if not title or not url:
                continue
            location = (
                data.get("location") or data.get("locations")
                or data.get("street_address") or data.get("city") or ""
            )
            if isinstance(location, list):
                location = "; ".join(
                    str(item.get("name") or item.get("city") or item)
                    if isinstance(item, dict) else str(item)
                    for item in location
                )
            description = data.get("description") or data.get("job_description") or ""
            job = normalize_job({
                "source_id": ident,
                "company": company_name or data.get("company") or "",
                "title": title,
                "description": description,
                "location": location,
                "employment_type": data.get("employment_type") or data.get("type") or "",
                "job_url": urllib.parse.urljoin(base + "/", url),
                "published_at": data.get("posted_date") or data.get("date_posted") or "",
                "source": "Jibe",
            })
            jobs[job["job_url"]] = job
            if len(jobs) >= max_jobs:
                return list(jobs.values())
        total = int(payload.get("totalCount") or payload.get("total_count") or 0)
        if not rows or len(rows) < 100 or (total and page * 100 >= total):
            break
    return list(jobs.values())


def verify_company(board_slug):
    jobs = fetch_jobs(board_slug, max_pages=1, max_jobs=100, crawl_delay=5)
    if not jobs:
        raise RuntimeError("Jibe returned no usable public postings.")
    return len(jobs)
