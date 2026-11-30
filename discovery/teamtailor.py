"""Teamtailor public JSON Feed career-site connector."""
import json
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from urllib.parse import urlsplit

from discovery.parser import normalize_job


DELAY_SECONDS = 0.25


def _get_json(url, timeout):
    request = urllib.request.Request(
        url, headers={"User-Agent": "MyJobDiscovery/1.0", "Accept": "application/json"}
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as error:
        raise RuntimeError(f"Teamtailor returned HTTP {error.code}.") from error
    except urllib.error.URLError as error:
        raise RuntimeError(f"Could not connect to Teamtailor: {error.reason}") from error
    except json.JSONDecodeError as error:
        raise RuntimeError("Teamtailor returned invalid JSON.") from error
    if not isinstance(payload, dict) or not isinstance(payload.get("items"), list):
        raise ValueError("Unexpected Teamtailor JSON Feed response.")
    return payload


def _host(board_slug):
    value = str(board_slug).strip().lower()
    if not re.fullmatch(r"[a-z0-9-]+", value):
        raise ValueError("Teamtailor board_slug must be the employer subdomain.")
    return f"https://{value}.teamtailor.com"


def _location(posting):
    values = posting.get("jobLocation") or []
    if isinstance(values, dict):
        values = [values]
    labels = []
    for item in values:
        if not isinstance(item, dict):
            continue
        address = item.get("address") or {}
        parts = [
            address.get("addressLocality"), address.get("addressRegion"),
            address.get("addressCountry"),
        ]
        label = ", ".join(str(part) for part in parts if part)
        if label and label not in labels:
            labels.append(label)
    return "; ".join(labels)


def fetch_jobs(board_slug, company_name="", timeout=20, max_pages=30):
    host = _host(board_slug)
    next_url = f"{host}/jobs.json"
    seen_pages = set()
    jobs = {}
    for page in range(max_pages):
        if next_url in seen_pages:
            raise RuntimeError("Teamtailor feed repeated a pagination URL.")
        parts = urlsplit(next_url)
        if parts.scheme != "https" or parts.hostname != urlsplit(host).hostname:
            raise ValueError("Teamtailor next_url escaped the employer's career host.")
        seen_pages.add(next_url)
        if page:
            time.sleep(DELAY_SECONDS)
        payload = _get_json(next_url, timeout)
        if not company_name:
            company_name = str(payload.get("title") or board_slug)
        for item in payload["items"]:
            if not isinstance(item, dict):
                continue
            posting = item.get("_jobposting") or {}
            if not isinstance(posting, dict):
                continue
            url = item.get("url") or posting.get("url")
            title = posting.get("title") or item.get("title")
            if not url or not title:
                continue
            job = normalize_job({
                "source_id": posting.get("identifier") or url,
                "company": company_name,
                "title": title,
                "description": posting.get("description") or "",
                "location": _location(posting),
                "employment_type": posting.get("employmentType") or "",
                "job_url": url,
                "published_at": posting.get("datePosted") or "",
                "source": "Teamtailor",
            })
            jobs[job["job_url"]] = job
        next_url = payload.get("next_url")
        if not next_url:
            break
    return list(jobs.values())


def verify_company(board_slug):
    jobs = fetch_jobs(board_slug, max_pages=1)
    if not jobs:
        raise RuntimeError("Teamtailor returned no structured job postings.")
    return len(jobs)
