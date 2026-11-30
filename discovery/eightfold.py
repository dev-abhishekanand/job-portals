"""Microsoft's public Eightfold PCSX careers feed."""
import json
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from urllib.parse import urljoin, urlsplit

from discovery.parser import normalize_job


PAGE_SIZE = 10
REQUEST_DELAY_SECONDS = 0.25
USER_AGENT = "MyJobDiscovery/1.0 (+public-career-page-discovery)"


def _get_json(url, timeout):
    request = urllib.request.Request(
        url,
        headers={"User-Agent": USER_AGENT, "Accept": "application/json"},
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as error:
        raise RuntimeError(f"Microsoft careers returned HTTP {error.code}: {url}") from error
    except urllib.error.URLError as error:
        raise RuntimeError(f"Could not connect to Microsoft careers: {error.reason}") from error
    except json.JSONDecodeError as error:
        raise RuntimeError("Microsoft careers returned invalid JSON.") from error


def _posted_date(value):
    if value in (None, ""):
        return ""
    try:
        stamp = float(value)
        if stamp > 10_000_000_000:
            stamp /= 1000
        return datetime.fromtimestamp(stamp, tz=timezone.utc).date().isoformat()
    except (TypeError, ValueError, OSError, OverflowError):
        try:
            return datetime.fromisoformat(str(value).replace("Z", "+00:00")).date().isoformat()
        except ValueError:
            return ""


def _locations(position):
    values = (
        position.get("standardizedLocations")
        or position.get("locations")
        or position.get("primaryLocation")
        or position.get("primary_location")
        or []
    )
    if isinstance(values, (str, dict)):
        values = [values]
    output = []
    for item in values:
        if isinstance(item, dict):
            parts = [item.get("name"), item.get("city"), item.get("state"), item.get("country")]
            label = ", ".join(dict.fromkeys(str(part).strip() for part in parts if part))
        else:
            label = str(item).strip()
        if label and label not in output:
            output.append(label)
    return "; ".join(output)


def _safe_job_url(host, position):
    raw = (
        position.get("positionUrl")
        or position.get("position_url")
        or position.get("canonicalPositionUrl")
        or position.get("canonical_position_url")
        or ""
    )
    candidate = urljoin(f"https://{host}/", raw) if isinstance(raw, str) and raw.strip() else ""
    parts = urlsplit(candidate)
    if parts.scheme == "https" and parts.hostname == host:
        return candidate
    ident = str(position.get("id") or "").strip()
    return f"https://{host}/careers/job/{urllib.parse.quote(ident)}" if ident else ""


def fetch_jobs(board_slug, company_name="Microsoft", timeout=20,
               max_pages=100, max_details=200):
    """Fetch India postings from an Eightfold PCSX tenant, including job text."""
    parts = str(board_slug).strip().split("|", 1)
    if len(parts) != 2:
        raise ValueError("Eightfold board_slug must be 'careers-host|company-domain'.")
    host, domain = (part.strip().lower() for part in parts)
    if (
        not re.fullmatch(r"[a-z0-9.-]+", host)
        or not re.fullmatch(r"[a-z0-9.-]+", domain)
        or "." not in host
        or "." not in domain
    ):
        raise ValueError("Invalid Eightfold host or company domain.")

    positions = []
    total = 0
    for page in range(max_pages):
        params = urllib.parse.urlencode({
            "domain": domain,
            "query": "",
            "location": "India",
            "start": page * PAGE_SIZE,
            "sort_by": "timestamp",
        })
        payload = _get_json(f"https://{host}/api/pcsx/search?{params}", timeout)
        data = payload.get("data") if isinstance(payload, dict) else None
        if not isinstance(data, dict) or not isinstance(data.get("positions"), list):
            message = payload.get("message") if isinstance(payload, dict) else ""
            raise ValueError(
                f"Unexpected Eightfold PCSX response: {message or 'data.positions is missing'}"
            )
        rows = data["positions"]
        total = int(data.get("count") or total or 0)
        if not rows:
            break
        positions.extend(row for row in rows if isinstance(row, dict))
        if len(positions) >= total or len(rows) < PAGE_SIZE:
            break
        if page + 1 < max_pages:
            time.sleep(REQUEST_DELAY_SECONDS)

    jobs = []
    for index, position in enumerate(positions):
        ident = str(position.get("id") or "").strip()
        title = str(position.get("name") or position.get("posting_name") or position.get("title") or "").strip()
        job_url = _safe_job_url(host, position)
        if not ident or not title or not job_url:
            continue

        description = (
            position.get("jobDescription")
            or position.get("job_description")
            or ""
        )
        if index < max_details and not description:
            if jobs or index:
                time.sleep(REQUEST_DELAY_SECONDS)
            detail_query = urllib.parse.urlencode({
                "position_id": ident,
                "domain": domain,
                "hl": "en",
            })
            detail_url = f"https://{host}/api/pcsx/position_details?{detail_query}"
            try:
                detail_payload = _get_json(detail_url, timeout)
                detail_data = detail_payload.get("data", detail_payload) if isinstance(detail_payload, dict) else {}
                if isinstance(detail_data, dict):
                    description = detail_data.get("jobDescription") or detail_data.get("description") or ""
                    public_url = detail_data.get("publicUrl") or detail_data.get("positionUrl")
                    if public_url:
                        safe_detail_url = _safe_job_url(host, {"positionUrl": public_url, "id": ident})
                        if safe_detail_url:
                            job_url = safe_detail_url
            except (RuntimeError, ValueError):
                # Preserve the public listing even if an individual detail request fails.
                pass

        workplace_raw = str(
            position.get("workLocationOption")
            or position.get("work_location_option")
            or position.get("locationFlexibility")
            or ""
        ).strip().lower()
        workplace = (
            "Remote" if "remote" in workplace_raw
            else "Hybrid" if "hybrid" in workplace_raw
            else "Onsite" if "onsite" in workplace_raw or "on-site" in workplace_raw
            else ""
        )
        job = normalize_job({
            "source_id": ident,
            "company": company_name,
            "title": title,
            "description": description,
            "location": _locations(position),
            "workplace_type": workplace,
            "employment_type": position.get("employmentType") or position.get("employment_type") or "",
            "job_url": job_url,
            "published_at": _posted_date(position.get("postedTs") or position.get("creationTs")),
            "source": "MicrosoftEightfold",
        })
        jobs.append(job)

    return jobs


def verify_company(board_slug):
    jobs = fetch_jobs(board_slug, max_pages=2, max_details=0)
    if not jobs:
        raise RuntimeError("Microsoft Eightfold returned no India postings.")
    return len(jobs)
