"""LinkedIn Easy Apply discovery and application flow."""

from __future__ import annotations

from pathlib import Path
from urllib.parse import urlencode

from .browser import click_button, fill_fields, page_text
from .extract import canonical_host, job_key, normalize_job, screen_job
from .guards import classify_page_state, is_login_url, is_terminal_state
from .settings import keywords_for, locations_for

PORTAL = "linkedin"
BASE_URL = "https://www.linkedin.com/jobs/search/"
ALLOWED_HOSTS = ("linkedin.com",)


CARD_JS = """() => {
    const selectors = [
        'li.scaffold-layout__list-item',
        'li.jobs-search-results__list-item',
        'div.job-search-result__item',
        'div.base-card'
    ];
    let cards = [];
    selectors.forEach(selector => {
        document.querySelectorAll(selector).forEach(el => cards.push(el));
    });
    const unique = Array.from(new Set(cards));
    return unique.map(card => {
        const anchor = card.querySelector(
            'a.job-card-container__link, a.job-search-card__title, ' +
            'a.base-card__full-link, a[href*="/jobs/view/"]'
        );
        const titleEl = card.querySelector(
            '.job-card-list__title, .job-search-card__title, .base-search-card__title, h3'
        );
        const companyEl = card.querySelector(
            '.job-card-container__primary-description, ' +
            '.job-search-card__company-name, .base-search-card__subtitle, h4'
        );
        const locationEl = card.querySelector(
            '.job-card-container__metadata-item, .job-search-card__location, ' +
            '.base-search-card__metadata, .job-search-card__metadata-item'
        );
        const postedEl = card.querySelector(
            'time, .job-search-card__listdate, .job-card-container__listed-time'
        );
        const text = (card.innerText || '');
        return {
            title: titleEl ? (titleEl.innerText || '').trim() : '',
            company: companyEl ? (companyEl.innerText || '').trim() : '',
            location: locationEl ? (locationEl.innerText || '').trim() : '',
            posted: postedEl ? (postedEl.innerText || postedEl.getAttribute('datetime') || '').trim() : '',
            url: anchor ? anchor.href : '',
            apply_label: /easy apply/i.test(text) ? 'Easy Apply' : '',
            easy_apply: /easy apply/i.test(text) ? true : null,
        };
    }).filter(card => card.url);
}"""


def search_urls(config: dict, matching_profile: dict) -> list[str]:
    """Build LinkedIn searches restricted to Easy Apply and recent postings."""
    keywords = keywords_for(matching_profile, config)
    locations = locations_for(matching_profile, config)
    max_searches = max(1, int(config.get("max_searches") or 8))
    try:
        max_age_days = max(1, int(config.get("max_posted_age_days") or 3))
    except (TypeError, ValueError):
        max_age_days = 3

    urls: list[str] = []
    for keyword in keywords:
        for location in locations or ["India"]:
            params = {
                "keywords": keyword,
                "location": location,
                "f_TPR": f"r{max_age_days * 86400}",
            }
            if config.get("easy_apply_only", True):
                params["f_AL"] = "true"
            urls.append(f"{BASE_URL}?{urlencode(params)}")
            if len(urls) >= max_searches:
                return urls
    return urls


def extract_cards(page) -> list[dict]:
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
    """Collect eligible LinkedIn Easy Apply jobs from recent searches."""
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
            page.wait_for_timeout(1500)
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
    max_steps: int = 6,
) -> dict:
    """Open a LinkedIn job and complete its Easy Apply modal."""
    url = str(job.get("job_url") or "")
    host = canonical_host(url)
    if host and not any(host.endswith(allowed) for allowed in ALLOWED_HOSTS):
        return {"status": "skipped", "reason": "not a LinkedIn URL"}

    try:
        page.goto(url, wait_until="domcontentloaded", timeout=60000)
        page.wait_for_timeout(1200)
    except Exception as error:
        return {"status": "failed", "reason": type(error).__name__}

    state = classify_page_state(page_text(page))
    if is_login_url(getattr(page, "url", "")):
        return {"status": "login_required", "reason": "redirected to login"}
    if state in ("challenge", "login_required", "quota_reached", "already_applied"):
        return {"status": state, "reason": state}

    try:
        labels = [
            (button.inner_text() or "").strip().lower()
            for button in page.get_by_role("button").all()
        ]
    except Exception:
        labels = []
    if any(label in ("applied", "already applied") for label in labels):
        return {"status": "already_applied", "reason": "button already shows Applied"}

    clicked = click_button(page, (r"^\s*easy apply\s*$", r"easy apply"))
    if not clicked:
        return {"status": "skipped", "reason": "Easy Apply button not available"}

    page.wait_for_timeout(800)
    for _ in range(max_steps):
        state = classify_page_state(page_text(page))
        if state in ("challenge", "login_required", "quota_reached", "already_applied"):
            return {"status": state, "reason": state}
        if state == "success":
            return {"status": "applied", "reason": "success confirmation detected"}

        filled = fill_fields(page, applicant, resume_path)
        unresolved = filled.get("unresolved_required") or []
        if unresolved:
            return {
                "status": "needs_review",
                "reason": "unanswered required fields: " + ", ".join(unresolved[:5]),
            }

        if not submit:
            return {"status": "dry_run", "reason": "form prepared; submission disabled"}

        action = click_button(
            page,
            (
                r"submit\s+application",
                r"^\s*review\s*$",
                r"^\s*next\s*$",
                r"^\s*continue\s*$",
                r"^\s*submit\s*$",
            ),
        )
        if not action:
            return {"status": "failed", "reason": "no next/submit button found"}

        page.wait_for_timeout(1000)
        state = classify_page_state(page_text(page))
        if state == "success":
            return {"status": "applied", "reason": "success confirmation detected"}
        if is_terminal_state(state):
            return {"status": state, "reason": state}

    return {"status": "unverified", "reason": "step limit reached before confirmation"}
