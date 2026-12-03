"""Orchestrate portal discovery, quota enforcement and tracker updates."""

from __future__ import annotations

import time
from pathlib import Path

from discovery.deduplicator import normalize_url
from discovery.fingerprint import job_fingerprint
from tracking.store import JobTracker

from . import linkedin, naukri
from .browser import (
    load_applicant,
    page_text,
    persistent_page,
    resume_path_for,
)
from .extract import job_key
from .guards import classify_page_state, is_login_url
from .settings import (
    load_json,
    load_settings,
    portal_settings,
    slot_limit,
)
from .state import AutomationStore, local_today

PORTALS = {"naukri": naukri, "linkedin": linkedin}
BLOCKING_STATUSES = ("challenge", "login_required", "quota_reached")


def _index_tracker(tracker: JobTracker) -> tuple[set[str], set[str]]:
    applied_urls: set[str] = set()
    applied_fingerprints: set[str] = set()
    for job in tracker.list_jobs(limit=1_000_000):
        if job.get("application_status") in (None, "not_applied"):
            continue
        url = normalize_url(job.get("job_url") or "")
        if url:
            applied_urls.add(url)
        fingerprint = job.get("fingerprint") or job_fingerprint(job)
        if fingerprint:
            applied_fingerprints.add(str(fingerprint))
    return applied_urls, applied_fingerprints


def _mark_applied(tracker: JobTracker, job: dict, portal: str) -> None:
    url = job.get("job_url") or ""
    note = f"Applied automatically on {portal}."
    if not tracker.update_application(
        url,
        "applied",
        applied_via=f"{portal}-auto",
        notes=note,
    ):
        tracker.add_manual_job(
            company=str(job.get("company") or "Unknown company"),
            title=str(job.get("title") or "Untitled role"),
            job_url=url,
            location=str(job.get("location") or ""),
            source=str(job.get("source") or portal),
        )
        tracker.update_application(
            url,
            "applied",
            applied_via=f"{portal}-auto",
            notes=note,
        )


def _already_tracked(
    job: dict,
    applied_urls: set[str],
    applied_fingerprints: set[str],
) -> bool:
    url = normalize_url(job.get("job_url") or "")
    if url and url in applied_urls:
        return True
    fingerprint = job.get("fingerprint") or job_fingerprint(job)
    return bool(fingerprint and str(fingerprint) in applied_fingerprints)


def run_portal(
    portal: str,
    slot: str,
    *,
    settings: dict | None = None,
    submit: bool = False,
    limit: int | None = None,
    page=None,
    discover_fn=None,
    apply_fn=None,
    sleep=time.sleep,
    store: AutomationStore | None = None,
    tracker: JobTracker | None = None,
    today: str | None = None,
) -> dict:
    """Run one portal/slot batch.

    Real submission requires ``submit=True``; otherwise the browser prepares
    forms and reports what it would have done without clicking Submit.
    """
    if portal not in PORTALS:
        raise ValueError(f"Unknown portal: {portal}")
    if slot not in ("morning", "afternoon", "evening"):
        raise ValueError(f"Unknown slot: {slot}")

    settings = settings or load_settings()
    config = portal_settings(settings, portal)
    if not config.get("enabled", True):
        return {
            "portal": portal,
            "slot": slot,
            "submit": submit,
            "discovered": 0,
            "eligible": 0,
            "applied": 0,
            "dry_run": 0,
            "skipped": 0,
            "needs_review": 0,
            "errors": 0,
            "remaining_before": 0,
            "remaining_after": 0,
            "messages": ["portal disabled"],
            "attempts": [],
        }
    matching_profile = load_json(settings["matching_profile"])
    applicant = load_applicant(settings["applicant"])
    resume_path = resume_path_for(applicant, settings["applicant"])
    store = store or AutomationStore(settings["automation_db"])
    tracker = tracker or JobTracker(settings["tracker_db"])
    today = today or local_today()

    daily_limit = max(0, int(config.get("daily_limit") or 0))
    per_slot = slot_limit(settings, portal, slot)
    remaining = store.remaining_quota(
        portal,
        slot,
        daily_limit=daily_limit,
        slot_limit=per_slot,
        day=today,
    )
    if limit is not None:
        remaining = min(remaining, max(0, int(limit)))
    if not submit and limit is None:
        remaining = min(remaining, 5)

    summary = {
        "portal": portal,
        "slot": slot,
        "submit": submit,
        "discovered": 0,
        "eligible": 0,
        "applied": 0,
        "dry_run": 0,
        "skipped": 0,
        "needs_review": 0,
        "errors": 0,
        "remaining_before": remaining,
        "remaining_after": remaining,
        "messages": [],
        "attempts": [],
    }
    if remaining <= 0:
        summary["messages"].append("daily or slot quota already reached")
        return summary

    module = PORTALS[portal]
    discover_fn = discover_fn or module.discover
    apply_fn = apply_fn or module.apply_to_job
    applied_urls, applied_fingerprints = _index_tracker(tracker)

    def execute(active_page):
        jobs, messages = discover_fn(
            active_page,
            config,
            matching_profile,
            limit=max(remaining * 3, remaining + 10),
        )
        summary["messages"].extend(messages)
        summary["discovered"] = len(jobs)
        for job in jobs:
            if summary["applied"] >= remaining:
                break
            key = job_key(job)
            if store.attempt_exists(portal, key, day=today):
                summary["skipped"] += 1
                continue
            if store.was_applied(portal, key) or _already_tracked(
                job, applied_urls, applied_fingerprints
            ):
                store.record_attempt(
                    portal, slot, key, "already_applied",
                    reason="already actioned in tracker", day=today,
                )
                summary["skipped"] += 1
                summary["attempts"].append(
                    {"job": job, "status": "already_applied"}
                )
                continue

            summary["eligible"] += 1
            result = apply_fn(
                active_page,
                job,
                applicant,
                resume_path,
                config,
                submit=submit,
            )
            status = str(result.get("status") or "failed")
            reason = str(result.get("reason") or "")

            if status == "dry_run":
                summary["dry_run"] += 1
                summary["attempts"].append({"job": job, "status": status})
                # A dry run must not consume the real quota or block a later
                # real run on the same day.
                continue

            store.record_attempt(
                portal, slot, key, status, reason=reason, day=today
            )

            if status == "applied":
                summary["applied"] += 1
                _mark_applied(tracker, job, portal)
                applied_fingerprints.add(str(job.get("fingerprint") or ""))
                applied_urls.add(normalize_url(job.get("job_url") or ""))
            elif status == "already_applied":
                summary["skipped"] += 1
                _mark_applied(tracker, job, portal)
            elif status == "needs_review":
                summary["needs_review"] += 1
            elif status == "skipped":
                summary["skipped"] += 1
            else:
                summary["errors"] += 1

            summary["attempts"].append(
                {"job": job, "status": status, "reason": reason}
            )
            if status in BLOCKING_STATUSES:
                summary["messages"].append(f"stopped: {status}")
                break
            delay = float(config.get("delay_seconds") or 0)
            if submit and delay > 0:
                sleep(delay)

    if page is not None:
        execute(page)
    else:
        with persistent_page(config["user_data_dir"], headless=False) as (_, active_page):
            active_page.goto(
                "https://www.naukri.com/" if portal == "naukri"
                else "https://www.linkedin.com/feed/",
                wait_until="domcontentloaded",
                timeout=60000,
            )
            state = classify_page_state(page_text(active_page))
            if is_login_url(getattr(active_page, "url", "")):
                state = "login_required"
            if state in BLOCKING_STATUSES:
                summary["messages"].append(f"stopped: {state}")
            else:
                execute(active_page)

    summary["remaining_after"] = store.remaining_quota(
        portal,
        slot,
        daily_limit=daily_limit,
        slot_limit=per_slot,
        day=today,
    )
    return summary


def login(portal: str, settings: dict | None = None) -> None:
    """Open a portal in the persistent profile and wait for manual login."""
    if portal not in PORTALS:
        raise ValueError(f"Unknown portal: {portal}")
    settings = settings or load_settings()
    config = portal_settings(settings, portal)
    url = (
        "https://www.naukri.com/nlogin/login"
        if portal == "naukri"
        else "https://www.linkedin.com/login"
    )
    with persistent_page(config["user_data_dir"], headless=False) as (_, page):
        page.goto(url, wait_until="domcontentloaded", timeout=60000)
        print(
            f"\nLog in to {portal.title()} in the browser window. "
            "Complete any OTP/CAPTCHA yourself."
        )
        print("The session is saved in the local browser profile; no password is stored.")
        input("Press Enter here after you are logged in to close the browser...")
