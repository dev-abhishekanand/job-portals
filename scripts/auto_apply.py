"""Run one opt-in Naukri/LinkedIn auto-apply batch.

Submitting is disabled unless --apply is passed explicitly. Without it the
browser prepares forms and reports what it would do, but never clicks Submit.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from application_assistant.auto_apply.runner import login, run_portal
from application_assistant.auto_apply.settings import (
    DEFAULT_AUTO_APPLY_CONFIG,
    load_settings,
)


def _apply_overrides(settings, args):
    if args.automation_db:
        settings["automation_db"] = str(Path(args.automation_db).expanduser().resolve())
    if args.tracker_db:
        settings["tracker_db"] = str(Path(args.tracker_db).expanduser().resolve())
    if args.applicant:
        settings["applicant"] = str(Path(args.applicant).expanduser().resolve())
    if args.profile:
        settings["matching_profile"] = str(Path(args.profile).expanduser().resolve())
    return settings


def _print_summary(summary):
    print(
        "\n{portal} {slot}: discovered={discovered} eligible={eligible} "
        "applied={applied} dry_run={dry_run} skipped={skipped} "
        "needs_review={needs_review} errors={errors} remaining={remaining_after}".format(
            **summary
        )
    )
    for message in summary.get("messages") or []:
        print(f"  note: {message}")
    for attempt in summary.get("attempts") or []:
        job = attempt.get("job") or {}
        reason = attempt.get("reason") or ""
        print(
            "  {status:16} {company} | {title} | {location}{reason}".format(
                status=attempt.get("status", ""),
                company=job.get("company") or "?",
                title=job.get("title") or "?",
                location=job.get("location") or "?",
                reason=f" [{reason}]" if reason else "",
            )
        )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--portal", choices=("naukri", "linkedin", "all"), default="naukri",
        help="Portal to run.",
    )
    parser.add_argument(
        "--slot", choices=("morning", "afternoon", "evening"),
        help="Daily quota slot (required unless --login).",
    )
    parser.add_argument("--limit", type=int, default=None, help="Optional cap for this run.")
    parser.add_argument(
        "--apply", action="store_true",
        help="Actually click Submit. Without this flag the run is a dry run.",
    )
    parser.add_argument(
        "--login", action="store_true",
        help="Open the portal and wait for you to log in, then exit.",
    )
    parser.add_argument(
        "--config", default=str(DEFAULT_AUTO_APPLY_CONFIG),
        help="Path to auto_apply.json.",
    )
    parser.add_argument("--applicant", help="Override config/applicant.json path.")
    parser.add_argument("--profile", help="Override config/profile.json path.")
    parser.add_argument("--tracker-db", help="Override the job tracker database.")
    parser.add_argument("--automation-db", help="Override the automation state database.")
    args = parser.parse_args()

    settings = _apply_overrides(load_settings(args.config), args)
    portals = ("naukri", "linkedin") if args.portal == "all" else (args.portal,)

    if args.login:
        for portal in portals:
            login(portal, settings)
        return 0

    if not args.slot:
        parser.error("--slot is required unless --login is used")

    failures = 0
    for portal in portals:
        try:
            summary = run_portal(
                portal,
                args.slot,
                settings=settings,
                submit=bool(args.apply),
                limit=args.limit,
            )
            _print_summary(summary)
        except Exception as error:
            failures += 1
            print(f"{portal}: ERROR {type(error).__name__}: {error}", file=sys.stderr)
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
