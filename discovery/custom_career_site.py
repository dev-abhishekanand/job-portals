"""Best-effort discovery from employer-owned career sites.

This connector reads public JobPosting JSON-LD from a careers landing page,
its same-site sitemap, and linked job-detail pages. It does not execute
JavaScript, bypass access controls, or submit applications.
"""
import json
import re
import time
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
from html.parser import HTMLParser
from urllib.parse import urljoin, urlsplit

from discovery.parser import normalize_job


USER_AGENT = "MyJobDiscovery/1.0 (+public-career-page-discovery)"
JOB_PATH_HINT = re.compile(r"(job|career|position|opening|requisition|vacanc)", re.I)
MAX_JOB_PAGES = 60
REQUEST_DELAY_SECONDS = 0.15


class _PageParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.scripts = []
        self.links = []
        self._script_type = ""
        self._script_parts = []
        self._in_script = False

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag.lower() == "script":
            self._in_script = True
            self._script_type = attrs.get("type", "").lower()
            self._script_parts = []
        elif tag.lower() == "a" and attrs.get("href"):
            self.links.append(attrs["href"])

    def handle_data(self, data):
        if self._in_script:
            self._script_parts.append(data)

    def handle_endtag(self, tag):
        if tag.lower() == "script" and self._in_script:
            if "ld+json" in self._script_type:
                self.scripts.append("".join(self._script_parts))
            self._in_script = False
            self._script_type = ""
            self._script_parts = []


def _fetch(url, timeout):
    request = urllib.request.Request(
        url,
        headers={
            "User-Agent": USER_AGENT,
            "Accept": "text/html,application/xhtml+xml,application/xml,text/xml,*/*",
        },
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return response.read().decode("utf-8", errors="replace")
    except urllib.error.HTTPError as error:
        raise RuntimeError(f"Career site returned HTTP {error.code}: {url}") from error
    except urllib.error.URLError as error:
        raise RuntimeError(f"Could not connect to career site: {error.reason}") from error


def _walk_json(value):
    if isinstance(value, list):
        for item in value:
            yield from _walk_json(item)
    elif isinstance(value, dict):
        types = value.get("@type", [])
        if isinstance(types, str):
            types = [types]
        if any(str(item).lower() == "jobposting" for item in types):
            yield value
        for key, child in value.items():
            if key != "@context":
                yield from _walk_json(child)


def _text(value):
    if isinstance(value, str):
        return re.sub(r"\s+", " ", value).strip()
    if isinstance(value, dict):
        return _text(value.get("name") or value.get("value") or "")
    if isinstance(value, list):
        return ", ".join(filter(None, (_text(item) for item in value)))
    return ""


def _location(job):
    locations = job.get("jobLocation") or job.get("applicantLocationRequirements") or []
    if isinstance(locations, dict):
        locations = [locations]
    names = []
    for item in locations:
        if not isinstance(item, dict):
            continue
        address = item.get("address") or item
        if isinstance(address, dict):
            parts = [
                address.get("addressLocality"),
                address.get("addressRegion"),
                address.get("addressCountry"),
            ]
            label = ", ".join(str(part) for part in parts if part)
        else:
            label = _text(address)
        if label and label not in names:
            names.append(label)
    return "; ".join(names)


def _extract_postings(html, page_url, company_name):
    parser = _PageParser()
    parser.feed(html)
    jobs = []
    for raw_script in parser.scripts:
        try:
            payload = json.loads(raw_script.strip())
        except (json.JSONDecodeError, TypeError):
            continue
        for item in _walk_json(payload):
            identifier = item.get("identifier") or {}
            source_id = (
                identifier.get("value") if isinstance(identifier, dict)
                else identifier
            )
            job_url = urljoin(page_url, item.get("url") or page_url)
            workplace = "Remote" if str(item.get("jobLocationType", "")).upper() == "TELECOMMUTE" else ""
            locations = _location(item)
            if not workplace and re.search(r"\bremote\b", locations, re.I):
                workplace = "Remote"
            raw = {
                "source_id": str(source_id or job_url),
                "company": company_name or _text(item.get("hiringOrganization")),
                "title": item.get("title") or item.get("name") or "",
                "description": item.get("description") or "",
                "location": locations,
                "workplace_type": workplace,
                "employment_type": _text(item.get("employmentType")),
                "job_url": job_url,
                "published_at": item.get("datePosted") or "",
                "source": "CustomCareerSite",
            }
            if raw["title"] and raw["job_url"]:
                jobs.append(raw)
    return jobs, parser.links


def _same_site(url, start_url):
    candidate = urlsplit(url)
    origin = urlsplit(start_url)
    if candidate.scheme not in ("http", "https") or not candidate.hostname:
        return False
    host = candidate.hostname.lower()
    root = (origin.hostname or "").lower()
    return (
        host == root
        or host.endswith("." + root)
        or (host.count(".") >= 1 and root.endswith("." + host))
    )


def _sitemap_urls(career_url, timeout):
    parts = urlsplit(career_url)
    root = f"{parts.scheme}://{parts.netloc}"
    candidates = [urljoin(root, "/sitemap.xml"), urljoin(career_url, "sitemap.xml")]
    found = []
    for sitemap in dict.fromkeys(candidates):
        try:
            xml_text = _fetch(sitemap, timeout)
            root_element = ET.fromstring(xml_text)
        except (RuntimeError, ET.ParseError):
            continue
        for element in root_element.iter():
            if element.tag.rsplit("}", 1)[-1].lower() == "loc" and element.text:
                found.append(urljoin(sitemap, element.text.strip()))
        if found:
            break
    return found


def fetch_jobs(career_url: str, company_name: str = "", timeout: int = 20,
               max_job_pages: int = MAX_JOB_PAGES) -> list[dict]:
    """Read public JobPosting JSON-LD from a company-owned career site."""
    career_url = str(career_url).strip()
    parts = urlsplit(career_url)
    if parts.scheme not in ("http", "https") or not parts.netloc:
        raise ValueError("A complete HTTP(S) employer career-page URL is required.")

    page_urls = [career_url]
    for candidate in _sitemap_urls(career_url, timeout):
        if _same_site(candidate, career_url) and JOB_PATH_HINT.search(urlsplit(candidate).path):
            page_urls.append(candidate)

    jobs_by_url = {}
    visited = set()
    queue = list(dict.fromkeys(page_urls))
    index = 0
    while index < len(queue) and len(visited) < max_job_pages + 1:
        page_url = queue[index]
        index += 1
        if page_url in visited:
            continue
        visited.add(page_url)
        if len(visited) > 1:
            time.sleep(REQUEST_DELAY_SECONDS)
        try:
            page = _fetch(page_url, timeout)
        except RuntimeError:
            if page_url == career_url:
                raise
            continue
        postings, links = _extract_postings(page, page_url, company_name)
        for job in postings:
            jobs_by_url[job["job_url"]] = job

        if page_url == career_url:
            for href in links:
                absolute = urljoin(career_url, href)
                if (
                    _same_site(absolute, career_url)
                    and JOB_PATH_HINT.search(urlsplit(absolute).path)
                    and absolute not in visited
                    and absolute not in queue
                ):
                    queue.append(absolute)
                    if len(queue) >= max_job_pages + 1:
                        break

    return list(jobs_by_url.values())


def verify_company(career_url: str) -> int:
    """Require at least one structured job to distinguish extraction from reachability."""
    jobs = fetch_jobs(career_url)
    if not jobs:
        raise RuntimeError(
            "Career page was reachable, but no JobPosting JSON-LD was discovered. "
            "This site needs a company-specific public endpoint or HTML adapter."
        )
    return len(jobs)
