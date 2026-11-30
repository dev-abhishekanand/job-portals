"""Phenom People public employer-career-site widget connector."""
import json
import re
import time
import urllib.error
import urllib.request
from urllib.parse import urlsplit

from discovery.parser import normalize_job


DELAY_SECONDS = 0.5
PAGE_SIZE = 100
MAX_RESULT_WINDOW = 10000


def _post_widget(host, payload, timeout):
    body = json.dumps(payload).encode("utf-8")
    request = urllib.request.Request(
        f"https://{host}/widgets",
        data=body,
        headers={
            "User-Agent": "MyJobDiscovery/1.0",
            "Accept": "application/json",
            "Content-Type": "application/json",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            data = json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as error:
        raise RuntimeError(f"Phenom career widget returned HTTP {error.code}.") from error
    except urllib.error.URLError as error:
        raise RuntimeError(f"Could not connect to Phenom career site: {error.reason}") from error
    except json.JSONDecodeError as error:
        raise RuntimeError("Phenom career widget returned invalid JSON.") from error
    if not isinstance(data, dict):
        raise ValueError("Unexpected Phenom widget response.")
    return data


def _parse_board(board_slug):
    parts = str(board_slug).strip().split("|")
    if len(parts) != 4:
        raise ValueError(
            "Phenom board_slug must be 'career-host|refNum|country|language'."
        )
    host, ref_num, country, language = (part.strip() for part in parts)
    if not re.fullmatch(r"[A-Za-z0-9.-]+", host) or "." not in host:
        raise ValueError("Invalid Phenom career host.")
    if not re.fullmatch(r"[A-Za-z0-9_-]+", ref_num):
        raise ValueError("Invalid Phenom refNum.")
    if not re.fullmatch(r"[A-Za-z]{2,10}", country) or not re.fullmatch(r"[A-Za-z]{2,10}", language):
        raise ValueError("Invalid Phenom country or language code.")
    return host, ref_num, country.lower(), language.lower()


def _locations(values):
    if not isinstance(values, list):
        return str(values or "")
    result = []
    for value in values:
        if isinstance(value, dict):
            label = (
                value.get("cityStateCountry") or value.get("cityCountry")
                or value.get("cityState") or value.get("city")
                or value.get("location")
            )
        else:
            label = value
        if label and str(label) not in result:
            result.append(str(label))
    return "; ".join(result)


def fetch_jobs(board_slug, company_name="", timeout=30, max_jobs=500,
               include_details=True, max_details=100):
    """Fetch a bounded slice of a Phenom site's public listings and details."""
    host, ref_num, country, language = _parse_board(board_slug)
    lang = f"{language}_{country}"
    collected = []
    seen = set()
    offset = 0
    total = 0
    while offset < min(max_jobs, MAX_RESULT_WINDOW):
        payload = {
            "lang": lang,
            "deviceType": "desktop",
            "country": country,
            "pageName": "search-results",
            "ddoKey": "refineSearch",
            "from": offset,
            "size": PAGE_SIZE,
            "jobs": True,
            "counts": True,
            "siteType": "external",
            "keywords": "",
            "global": True,
            "selected_fields": {},
            "sort": {"order": "asc", "field": "dateCreated"},
            "refNum": ref_num,
        }
        response = _post_widget(host, payload, timeout)
        block = response.get("refineSearch")
        if not isinstance(block, dict) or block.get("status") != 200:
            raise ValueError("Phenom response omitted a successful refineSearch block.")
        data = block.get("data")
        if not isinstance(data, dict) or not isinstance(data.get("jobs"), list):
            raise ValueError("Phenom refineSearch response omitted data.jobs.")
        rows = data["jobs"]
        total = int(block.get("totalHits") or total or 0)
        if not rows:
            if offset == 0:
                raise RuntimeError("Phenom returned no postings; verify refNum/country/language.")
            break
        before = len(seen)
        for raw in rows:
            if not isinstance(raw, dict):
                continue
            ident = str(raw.get("jobSeqNo") or "").strip()
            if not ident or ident in seen:
                continue
            if not ident.startswith(ref_num):
                raise ValueError("Phenom jobSeqNo does not match configured refNum.")
            seen.add(ident)
            collected.append(raw)
        if len(seen) == before:
            raise RuntimeError("Phenom pagination repeated a page without new job IDs.")
        offset += len(rows)
        if offset >= total or len(collected) >= max_jobs or len(rows) < PAGE_SIZE:
            break
        if offset < min(total, max_jobs, MAX_RESULT_WINDOW):
            time.sleep(DELAY_SECONDS)

    jobs = []
    for index, raw in enumerate(collected[:max_jobs]):
        ident = raw["jobSeqNo"]
        detail = {}
        if include_details and index < max_details:
            time.sleep(DELAY_SECONDS)
            detail_payload = _post_widget(host, {
                "lang": lang,
                "deviceType": "desktop",
                "country": country,
                "pageName": "job",
                "ddoKey": "jobDetail",
                "jobSeqNo": ident,
                "siteType": "external",
                "refNum": ref_num,
            }, timeout)
            block = detail_payload.get("jobDetail")
            data = block.get("data") if isinstance(block, dict) else None
            detail = data.get("job") if isinstance(data, dict) else None
            if not isinstance(detail, dict):
                detail = {}

        title = detail.get("title") or raw.get("title") or raw.get("jobTitle") or ""
        if not title:
            continue
        location_values = (
            detail.get("multiLocation") or raw.get("multi_location")
            or detail.get("location") or raw.get("location") or []
        )
        location = _locations(location_values)
        description = detail.get("description") or raw.get("description") or ""
        url = f"https://{host}/{country}/{language}/job/{ident}"
        apply_url = detail.get("applyUrl")
        job = normalize_job({
            "source_id": ident,
            "company": company_name or detail.get("companyName") or "",
            "title": title,
            "description": description,
            "location": location,
            "workplace_type": detail.get("locationType") or detail.get("remoteType") or "",
            "employment_type": detail.get("type") or "",
            "job_url": apply_url if isinstance(apply_url, str) and apply_url.startswith("https://") else url,
            "published_at": detail.get("postedDate") or "",
            "source": "Phenom",
        })
        jobs.append(job)
    return jobs


def verify_company(board_slug):
    jobs = fetch_jobs(board_slug, max_jobs=5, include_details=False)
    if not jobs:
        raise RuntimeError("Phenom returned no public job postings.")
    return len(jobs)
