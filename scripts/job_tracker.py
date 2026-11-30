import argparse
import sys
from datetime import date
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from tracking.store import APPLICATION_STATUSES, JobTracker


def _add_application_fields(command):
    command.add_argument("--applied-at", help="Application date: YYYY-MM-DD.")
    command.add_argument("--follow-up", help="Follow-up date: YYYY-MM-DD.")
    command.add_argument("--clear-follow-up", action="store_true")
    command.add_argument("--notes", help="Recruiter response, next step or other notes.")
    command.add_argument("--applied-via", help="Company website, referral, LinkedIn, etc.")
    command.add_argument("--application-id", help="Employer requisition/application reference.")
    command.add_argument("--recruiter", help="Recruiter or contact name.")
    command.add_argument("--resume-version", help="Resume filename/version used.")


def build_parser():
    parser = argparse.ArgumentParser(
        description="Manage your private local job and application tracker."
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    listing = subparsers.add_parser("list", help="List discovered or saved jobs.")
    listing.add_argument("--match", choices=("strong", "potential", "rejected"))
    listing.add_argument("--status", choices=APPLICATION_STATUSES)
    listing.add_argument("--limit", type=int, default=50)

    add = subparsers.add_parser("add", help="Manually save a job not found by the scanner.")
    add.add_argument("--company", required=True)
    add.add_argument("--title", required=True)
    add.add_argument("--url", required=True)
    add.add_argument("--location", default="")
    add.add_argument("--source", default="manual")
    add.add_argument("--description", default="")

    apply = subparsers.add_parser("apply", help="Mark a saved job as applied.")
    apply.add_argument("--url", required=True, help="Exact job URL.")
    _add_application_fields(apply)

    update = subparsers.add_parser("update", help="Update an application's status.")
    update.add_argument("--url", required=True, help="Exact job URL.")
    update.add_argument("--status", required=True, choices=APPLICATION_STATUSES)
    _add_application_fields(update)

    applications = subparsers.add_parser("applications", help="List jobs you have applied to or progressed.")
    applications.add_argument("--status", choices=APPLICATION_STATUSES)
    applications.add_argument("--limit", type=int, default=100)

    dashboard = subparsers.add_parser("dashboard", help="Show application pipeline totals.")
    history = subparsers.add_parser("history", help="Show status-change history for a job.")
    history.add_argument("--url", required=True)

    digest = subparsers.add_parser("digest", help="Show newly discovered shortlisted jobs.")
    digest.add_argument("--days", type=int, default=1)

    followups = subparsers.add_parser("follow-ups", help="Show overdue and upcoming follow-ups.")
    followups.add_argument("--days", type=int, default=7)

    export = subparsers.add_parser("export", help="Export saved jobs or application records.")
    export.add_argument("--output", default="data/jobs_export.csv")
    export.add_argument("--shortlisted-only", action="store_true")
    export.add_argument("--applications", action="store_true",
                        help="Export only jobs with an application status.")

    return parser


def _validate_dates(args):
    for value, label in ((args.applied_at, "applied-at"), (args.follow_up, "follow-up")):
        if value:
            try:
                date.fromisoformat(value)
            except ValueError:
                raise SystemExit(f"{label} must use YYYY-MM-DD format.")


def print_jobs(title, jobs):
    print(f"\\n{title} ({len(jobs)})")
    if not jobs:
        print("  None")
        return
    for index, job in enumerate(jobs, start=1):
        print(
            f"{index}. [{job['score']}/100] {job['title']} | "
            f"{job['company']} | {job['location'] or 'Location unknown'}"
        )
        print(
            f"   Match: {job['match_status']} | "
            f"Application: {job['application_status']} | "
            f"Applied: {job.get('applied_at') or '-'} | "
            f"Follow-up: {job.get('follow_up_date') or '-'}"
        )
        if job.get("applied_via"):
            print(f"   Applied via: {job['applied_via']}")
        if job.get("application_id"):
            print(f"   Application ID: {job['application_id']}")
        if job.get("recruiter"):
            print(f"   Recruiter: {job['recruiter']}")
        if job.get("resume_version"):
            print(f"   Resume: {job['resume_version']}")
        if job.get("notes"):
            print(f"   Notes: {job['notes']}")
        print(f"   {job['job_url']}")


def _update_args(tracker, args, status):
    _validate_dates(args)
    found = tracker.update_application(
        args.url, status,
        applied_at=args.applied_at,
        follow_up_date=args.follow_up,
        notes=args.notes,
        clear_follow_up=args.clear_follow_up,
        applied_via=args.applied_via,
        application_id=args.application_id,
        recruiter=args.recruiter,
        resume_version=args.resume_version,
    )
    if not found:
        raise SystemExit("Job URL not found. Run a scan or save it first with the add command.")
    print(f"Application updated: {status}")


def main():
    args = build_parser().parse_args()
    tracker = JobTracker()

    if args.command == "add":
        added = tracker.add_manual_job(
            args.company, args.title, args.url, args.location,
            args.source, args.description,
        )
        if not added:
            print("This job URL is already in the tracker.")
        else:
            print("Job saved. You can now mark it applied using the apply command.")
    elif args.command == "apply":
        _update_args(tracker, args, "applied")
    elif args.command == "update":
        _update_args(tracker, args, args.status)
    elif args.command == "list":
        jobs = tracker.list_jobs(args.match, args.status, max(1, args.limit))
        print_jobs("SAVED JOBS", jobs)
    elif args.command == "applications":
        jobs = tracker.list_applications(args.status, args.limit)
        print_jobs("APPLICATION PIPELINE", jobs)
    elif args.command == "dashboard":
        data = tracker.application_dashboard()
        print("\\n========== APPLICATION DASHBOARD ==========")
        print(f"Total applications: {data['total_applications']}")
        for status in APPLICATION_STATUSES:
            if status != "not_applied":
                print(f"{status.replace('_', ' ').title():14}: {data['by_status'][status]}")
        print(f"Follow-ups due:   {data['due_follow_ups']}")
    elif args.command == "history":
        events = tracker.application_history(args.url)
        print(f"\\nAPPLICATION HISTORY ({len(events)})")
        for event in events:
            print(
                f"- {event['changed_at']} | {event['status']} | "
                f"applied={event['applied_at'] or '-'} | "
                f"follow-up={event['follow_up_date'] or '-'}"
            )
            if event["notes"]:
                print(f"  {event['notes']}")
        if not events:
            print("No status changes recorded for this URL.")
    elif args.command == "digest":
        if args.days < 1:
            raise SystemExit("--days must be at least 1.")
        groups = tracker.new_matches(args.days)
        print_jobs(f"NEW STRONG MATCHES - LAST {args.days} DAY(S)", groups["strong"])
        print_jobs(f"NEW POTENTIAL MATCHES - LAST {args.days} DAY(S)", groups["potential"])
    elif args.command == "follow-ups":
        if args.days < 0:
            raise SystemExit("--days cannot be negative.")
        jobs = tracker.upcoming_follow_ups(args.days)
        print_jobs(f"OVERDUE / UPCOMING FOLLOW-UPS (NEXT {args.days} DAYS)", jobs)
    elif args.command == "export":
        if args.applications:
            count = tracker.export_applications_csv(args.output)
        else:
            count = tracker.export_csv(args.output, args.shortlisted_only)
        print(f"Exported {count} records to {Path(args.output).resolve()}")


if __name__ == "__main__":
    main()
