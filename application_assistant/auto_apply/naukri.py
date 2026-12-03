"""Naukri portal discovery and one-click (in-portal) application flow.

The workflow uses the logged-in browser profile. It never stores a password,
never solves CAPTCHA/OTP, and deliberately skips postings whose only apply path
leaves Naukri for a company site.
"""

from __future__ import annotations

import re
from pathlib import Path
from urllib.parse import quote_plus

from .browser import fill_fields, page_text
from .extract import canonical_host, job_key, normalize_job, screen_job
from .guards import classify_page_state, flatten, is_login_url
from .settings import keywords_for, locations_for

PORTAL = "naukri"
BASE_URL = "https://www.naukri.com/"
ALLOWED_HOSTS = ("naukri.com",)


CARD_JS = """() => {
    const selectors = [
        'div.srp-jobtuple-wrapper',
        'div.cust-job-tuple',
        'article.jobTuple',
        'div.job-tuple'
    ];
    let cards = [];
    selectors.forEach(selector => {
        document.querySelectorAll(selector).forEach(el => cards.push(el));
    });
    const unique = Array.from(new Set(cards));
    return unique.map(card => {
        const titleEl = card.querySelector(
            'a.title, h2 a, a[href*="job-detail"], a[href*="jobs/"]'
        );
        const companyEl = card.querySelector(
            'a.subtitle, .companyInfo a, .company-name, a[href*="/company/"]'
        );
        const locationEl = card.querySelector(
            '.location, .locations, .job-location, li.location'
        );
        const postedEl = card.querySelector(
            '.job-post-day, .daysAgo, .freshness, .job-posted, span[class*="daysAgo"]'
        );
        const buttons = Array.from(card.querySelectorAll('button, a.button'))
            .map(el => (el.innerText || '').trim())
            .filter(Boolean);
        return {
            title: titleEl ? (titleEl.innerText || '').trim() : '',
            company: companyEl ? (companyEl.innerText || '').trim() : '',
            location: locationEl ? (locationEl.innerText || '').trim() : '',
            posted: postedEl ? (postedEl.innerText || '').trim() : '',
            url: titleEl ? titleEl.href : '',
            apply_label: buttons.join(' | '),
            easy_apply: !buttons.some(text => /company site|company website/i.test(text)),
        };
    }).filter(card => card.url);
}"""


def _slug(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")


def search_urls(config: dict, matching_profile: dict) -> list[str]:
    """Build freshness-sorted Naukri search URLs for the configured profile."""
    keywords = keywords_for(matching_profile, config)
    locations = locations_for(matching_profile, config) or ["India"]
    max_searches = max(1, int(config.get("max_searches") or 8))

    # Cover every role once in the primary location before spending the
    # remaining searches on the candidate's other preferred cities.
    pairs = [(keyword, locations[0]) for keyword in keywords]
    for location in locations[1:]:
        pairs.extend((keyword, location) for keyword in keywords)

    urls: list[str] = []
    for keyword, location in pairs:
        keyword_slug = _slug(keyword)
        location_slug = _slug(location)
        path = (
            f"{keyword_slug}-jobs-in-{location_slug}"
            if location_slug else f"{keyword_slug}-jobs"
        )
        url = f"{BASE_URL}{path}?k={quote_plus(keyword)}"
        if location:
            url += f"&l={quote_plus(location)}"
        url += "&sort=f"
        urls.append(url)
        if len(urls) >= max_searches:
            break
    return urls


def extract_cards(page) -> list[dict]:
    """Read visible job cards through the DOM; no private API is used."""
    try:
        cards = page.evaluate(CARD_JS)
    except Exception:
        return []
    return cards if isinstance(cards, list) else []


def discover(
    page,
    config: dict,
    matching_profile: dict,
    *,
    limit: int | None = None,
) -> tuple[list[dict], list[str]]:
    """Collect eligible Naukri jobs from the configured searches."""
    jobs: list[dict] = []
    seen: set[str] = set()
    messages: list[str] = []

    for url in search_urls(config, matching_profile):
        state = classify_page_state(page_text(page))
        if is_login_url(getattr(page, "url", "")) or state in (
            "challenge", "login_required", "quota_reached"
        ):
            messages.append(f"stopped: {state}")
            break
        try:
            page.goto(url, wait_until="domcontentloaded", timeout=60000)
            page.wait_for_timeout(1200)
        except Exception as error:
            messages.append(f"search failed: {type(error).__name__}")
            continue

        state = classify_page_state(page_text(page))
        if is_login_url(getattr(page, "url", "")) or state in (
            "challenge", "login_required", "quota_reached"
        ):
            messages.append(f"stopped: {state}")
            break

        for card in extract_cards(page):
            job = normalize_job(card, PORTAL)
            if not job:
                continue
            key = job_key(job)
            if key in seen:
                continue
            eligible, reason = screen_job(job, config, matching_profile, PORTAL)
            if not eligible:
                continue
            seen.add(key)
            jobs.append(job)
            if limit and len(jobs) >= limit:
                return jobs, messages
    return jobs, messages


def apply_to_job(
    page,
    job: dict,
    applicant: dict,
    resume_path: Path | None,
    config: dict,
    *,
    submit: bool,
) -> dict:
    """Open a Naukri job and submit only its in-portal application."""
    url = str(job.get("job_url") or "")
    host = canonical_host(url)
    if host and not any(host.endswith(allowed) for allowed in ALLOWED_HOSTS):
        return {"status": "skipped", "reason": "not a Naukri URL"}

    try:
        page.goto(url, wait_until="domcontentloaded", timeout=60000)
        page.wait_for_timeout(1000)
    except Exception as error:
        return {"status": "failed", "reason": type(error).__name__}

    state = classify_page_state(page_text(page))
    if is_login_url(getattr(page, "url", "")):
        return {"status": "login_required", "reason": "redirected to login"}
    if state in ("challenge", "login_required", "quota_reached", "already_applied"):
        return {"status": state, "reason": state}

    try:
        labels = [
            flatten(button.inner_text() or "")
            for button in page.get_by_role("button").all()
        ]
    except Exception:
        labels = []
    if any(label in ("applied", "already applied") for label in labels):
        return {"status": "already_applied", "reason": "button already shows Applied"}
    all_buttons = " ".join(labels)
    if "company site" in all_buttons or "company website" in all_buttons:
        return {"status": "skipped", "reason": "external company-site apply only"}

    from .browser import click_button

    clicked = click_button(page, (r"^\s*apply\s*$", r"^\s*apply now\s*$"))
    if not clicked:
        return {"status": "skipped", "reason": "no in-portal Apply button"}

    page.wait_for_timeout(800)
    current_host = canonical_host(page.url)
    if current_host and not any(
        current_host.endswith(allowed) for allowed in ALLOWED_HOSTS
    ):
        return {"status": "skipped", "reason": "Apply opened an external company site"}
    state = classify_page_state(page_text(page))
    if state in ("challenge", "login_required", "quota_reached", "already_applied"):
        return {"status": state, "reason": state}

    filled = fill_fields(page, applicant, resume_path)
    unresolved = filled.get("unresolved_required") or []
    if unresolved:
        return {
            "status": "needs_review",
            "reason": "unanswered required fields: " + ", ".join(unresolved[:5]),
        }

    if not submit:
        return {"status": "dry_run", "reason": "form prepared; submission disabled"}

    final = click_button(
        page,
        (r"submit\s+and\s+apply", r"^\s*submit\s*$", r"^\s*confirm\s*$", r"^\s*apply\s*$"),
    )
    if not final:
        return {"status": "failed", "reason": "no submit button found"}

    page.wait_for_timeout(1200)
    state = classify_page_state(page_text(page))
    if state in ("challenge", "login_required", "quota_reached"):
        return {"status": state, "reason": state}
    if state in ("success", "already_applied"):
        return {"status": "applied", "reason": state}
    return {"status": "unverified", "reason": "submission clicked; confirmation not detected"}
