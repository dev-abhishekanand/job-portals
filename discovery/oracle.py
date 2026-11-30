"""Public Oracle Recruiting Cloud Candidate Experience jobs feed."""
import json
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from urllib.parse import urlsplit

from discovery.parser import normalize_job


BASE_PATH = "/hcmRestApi/resources/latest"
DELAY_SECONDS = 0.25


def _request_json(url, timeout):
    request = urllib.request.Request(
        url, headers={"User-Agent": "MyJobDiscovery/1.0", "Accept": "application/json"}
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as error:
        raise RuntimeError(f"Oracle careers returned HTTP {error.code}.") from error
    except urllib.error.URLError as error:
        raise RuntimeError(f"Could not connect to Oracle careers: {error.reason}") from error
    except json.JSONDecodeError as error:
        raise RuntimeError("Oracle careers returned invalid JSON.") from error
    if not isinstance(payload, dict):
        raise ValueError("Unexpected Oracle response: expected a JSON object.")
    return payload


def _parse_board(board_slug):
    parts = str(board_slug).strip().split("|", 1)
    if len(parts) != 2:
        raise ValueError("Oracle board_slug must be 'tenant-host|site-number'.")
    host, site = (part.strip() for part in parts)
    if not re.fullmatch(r"[A-Za-z0-9.-]+", host) or not host.endswith("oraclecloud.com"):
        raise ValueError("Oracle tenant host must be an oraclecloud.com host.")
    if not re.fullmatch(r"CX(?:_[A-Za-z0-9]+)?", site):
        raise ValueError("Invalid Oracle Candidate Experience site number.")
    return f"https://{host}", site


def fetch_jobs(board_slug, company_name="Oracle", timeout=25,
               location="India", max_jobs=1000, include_details=True):
    """Read public candidate-facing Oracle Recruiting Cloud postings."""
    origin, site = _parse_board(board_slug)
    jobs = []
    seen = set()
    offset = 0
    page_size = 200
    total = None
    while offset < max_jobs:
        finder = [
            f"siteNumber={site}",
            f'location="{location.replace(chr(34), "")}"' if location else "",
            f"limit={page_size}",
            f"offset={offset}",
            "sortBy=POSTING_DATES_DESC",
        ]
        finder = [part for part in finder if part]
        params = urllib.parse.urlencode({
            "onlyData": "true",
            "expand": "requisitionList.secondaryLocations",
            "finder": "findReqs;" + ",".join(finder),
        })
        payload = _request_json(
            f"{origin}{BASE_PATH}/recruitingCEJobRequisitions?{params}", timeout
        )
        blocks = payload.get("items")
        if not isinstance(blocks, list) or not blocks or not isinstance(blocks[0], dict):
            raise ValueError("Oracle returned no requisition block; verify the site number.")
        block = blocks[0]
        rows = block.get("requisitionList")
        if not isinstance(rows, list):
            raise ValueError("Oracle response omitted requisitionList; refusing to treat it as empty.")
        total = int(block.get("TotalJobsCount") or total or 0)
        if not rows:
            break

        for raw in rows:
            if not isinstance(raw, dict):
                continue
            ident = str(raw.get("Id") or "").strip()
            title = str(raw.get("Title") or "").strip()
            if not ident or not title or ident in seen:
                continue
            seen.add(ident)
            description = raw.get("ShortDescriptionStr") or ""
            detail = {}
            if include_details and len(jobs) < 100:
                time.sleep(DELAY_SECONDS)
                detail_params = urllib.parse.urlencode({
                    "expand": "all",
                    "onlyData": "true",
                    "finder": f'ById;Id="{ident}",siteNumber={site}',
                })
                try:
                    detail_payload = _request_json(
                        f"{origin}{BASE_PATH}/recruitingCEJobRequisitionDetails?{detail_params}",
                        timeout,
                    )
                    detail_rows = detail_payload.get("items") or []
                    if detail_rows and isinstance(detail_rows[0], dict):
                        detail = detail_rows[0]
                except (RuntimeError, ValueError):
                    detail = {}

            full_description = " ".join(
                str(detail.get(key) or "") for key in (
                    "ExternalDescriptionStr", "ExternalQualificationsStr",
                    "ExternalResponsibilitiesStr",
                )
            ) or description
            location_text = str(raw.get("PrimaryLocation") or "")
            country = str(raw.get("PrimaryLocationCountry") or "")
            if country and country.lower() not in location_text.lower():
                location_text = ", ".join(part for part in (location_text, country) if part)
            secondary = raw.get("secondaryLocations") or []
            if isinstance(secondary, list):
                extras = [
                    str(item.get("LocationName") or item.get("Name") or "")
                    for item in secondary if isinstance(item, dict)
                ]
                location_text = "; ".join([location_text] + [x for x in extras if x])
            workplace = str(
                detail.get("WorkplaceType") or raw.get("WorkplaceType") or ""
            )
            url = f"{origin}/hcmUI/CandidateExperience/en/sites/{site}/job/{urllib.parse.quote(ident)}"
            jobs.append(normalize_job({
                "source_id": ident,
                "company": company_name,
                "title": title,
                "description": full_description,
                "location": location_text,
                "workplace_type": workplace,
                "employment_type": detail.get("JobType") or "",
                "job_url": url,
                "published_at": raw.get("PostedDate") or detail.get("ExternalPostedStartDate") or "",
                "source": "OracleRecruitingCloud",
            }))
            if len(jobs) >= max_jobs:
                break

        if len(jobs) >= max_jobs or not rows or (
            total and offset + len(rows) >= total
        ):
            break
        offset += page_size
        time.sleep(DELAY_SECONDS)

    return jobs


def verify_company(board_slug):
    jobs = fetch_jobs(board_slug, max_jobs=5, include_details=False)
    if not jobs:
        raise RuntimeError("Oracle Recruiting Cloud returned no India postings.")
    return len(jobs)
