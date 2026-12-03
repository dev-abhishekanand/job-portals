"""Local scheduler for Naukri/LinkedIn auto-apply and the daily LinkedIn post.

Run it once in a terminal (or through Windows Task Scheduler at logon):

    python scripts\\auto_apply_scheduler.py --apply

The scheduler only wakes at the configured local times. Quotas and the
once-per-day post rule are enforced by data/automation.db, so restarting the
process cannot double-apply the same batch.
"""

from __future__ import annotations

import argparse
import logging
import sys
import time
from datetime import datetime, timedelta
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from application_assistant.auto_apply.runner import run_portal
from application_assistant.auto_apply.settings import (
    DEFAULT_AUTO_APPLY_CONFIG,
    load_settings,
)
from application_assistant.daily_post import run_daily_post

SLOTS = ("morning", "afternoon", "evening")
LOG_PATH = PROJECT_ROOT / "logs" / "auto_apply.log"


def _task_times(settings: dict) -> list[tuple[str, str, str]]:
    schedule = settings.get("schedule") or {}
    tasks: list[tuple[str, str, str]] = []
    for portal in ("naukri", "linkedin"):
        if not (settings.get(portal) or {}).get("enabled", True):
            continue
        portal_schedule = schedule.get(portal) or {}
        for slot in SLOTS:
            value = portal_schedule.get(slot)
            if value:
                tasks.append((portal, slot, str(value)))
    post_time = schedule.get("post")
    if post_time:
        tasks.append(("post", "daily", str(post_time)))
    return tasks


def _parse_time(value: str) -> tuple[int, int]:
    try:
        hour, minute = str(value).strip().split(":", 1)
        hour_i, minute_i = int(hour), int(minute)
    except (TypeError, ValueError):
        raise ValueError(f"Invalid schedule time: {value!r}; use HH:MM") from None
    if not (0 <= hour_i <= 23 and 0 <= minute_i <= 59):
        raise ValueError(f"Invalid schedule time: {value!r}; use HH:MM")
    return hour_i, minute_i


def _next_due(value: str, now: datetime) -> datetime:
    hour, minute = _parse_time(value)
    due = now.replace(hour=hour, minute=minute, second=0, microsecond=0)
    if due <= now:
        due += timedelta(days=1)
    return due


def _run_task(portal: str, slot: str, settings: dict, submit: bool) -> None:
    if portal == "post":
        result = run_daily_post(settings=settings, submit=submit)
        logging.info("daily post: %s", result)
        print(f"daily post: {result.get('status')} ({result.get('topic', '')})")
        return
    result = run_portal(portal, slot, settings=settings, submit=submit)
    logging.info("%s %s: %s", portal, slot, result)
    print(
        f"{portal} {slot}: applied={result.get('applied')} "
        f"dry_run={result.get('dry_run')} skipped={result.get('skipped')} "
        f"needs_review={result.get('needs_review')} errors={result.get('errors')}"
    )
    for message in result.get("messages") or []:
        print(f"  {message}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--config", default=str(DEFAULT_AUTO_APPLY_CONFIG),
        help="Path to auto_apply.json.",
    )
    parser.add_argument(
        "--apply", action="store_true",
        help="Allow real submissions/posts. Dry run by default unless config disables it.",
    )
    parser.add_argument(
        "--dry-run", action="store_true",
        help="Force dry run even if config has dry_run=false.",
    )
    parser.add_argument(
        "--once", action="store_true",
        help="Run every configured portal/slot plus the post once now, then exit.",
    )
    args = parser.parse_args()

    LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(
        filename=str(LOG_PATH),
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
    )

    settings = load_settings(args.config)
    submit = False if args.dry_run else (
        args.apply or settings.get("dry_run", True) is False
    )

    if args.once:
        for portal in ("naukri", "linkedin"):
            for slot in SLOTS:
                _run_task(portal, slot, settings, submit)
        _run_task("post", "daily", settings, submit)
        return 0

    tasks = _task_times(settings)
    if not tasks:
        print("No schedule times configured.")
        return 1
    print("Auto-apply scheduler started.")
    print(f"Submitting for real: {submit}")
    for portal, slot, value in tasks:
        print(f"  {portal:8} {slot:10} {value}")
    print("Press Ctrl+C to stop.")

    last_check = datetime.now() - timedelta(minutes=1)
    while True:
        now = datetime.now()
        next_task = min(tasks, key=lambda task: _next_due(task[2], now))
        due = _next_due(next_task[2], now)
        wait_seconds = max(1, min(3600, (due - now).total_seconds()))
        try:
            time.sleep(wait_seconds)
        except KeyboardInterrupt:
            print("\nStopped.")
            return 0

        now = datetime.now()
        for portal, slot, value in tasks:
            hour, minute = _parse_time(value)
            candidate = now.replace(
                hour=hour, minute=minute, second=0, microsecond=0
            )
            if candidate > now:
                candidate -= timedelta(days=1)
            # Catch a task that became due while a previous batch was running
            # or while the machine was asleep.
            if last_check < candidate <= now:
                try:
                    _run_task(portal, slot, settings, submit)
                except Exception as error:
                    logging.exception("%s %s failed", portal, slot)
                    print(f"{portal} {slot}: ERROR {type(error).__name__}: {error}")
        last_check = now


if __name__ == "__main__":
    raise SystemExit(main())
