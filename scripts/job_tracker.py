import argparse
import sys
from datetime import date
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from tracking.store import APPLICATION_STATUSES, JobTracker


def build_parser():
    parser = argparse.ArgumentParser(
        description="View and update your local persistent job tracker."
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    listing = subparsers.add_parser("list", help="List saved jobs.")
    listing.add_argument("--match", choices=("strong", "potential", "rejected"))
    listing.add_argument("--status", choices=APPLICATION_STATUSES)
    listing.add_argument("--limit", type=int, default=50)

    update = subparsers.add_parser("update", help="Update an application's status.")
    update.add_argument("--url", required=True, help="Exact job URL from the scan.")
    update.add_argument("--status", required=True, choices=APPLICATION_STATUSES)
    update.add_argument("--applied-at", help="Application date: YYYY-MM-DD.")
    update.add_argument("--follow-up", help="Follow-up date: YYYY-MM-DD.")
    update.add_argument("--clear-follow-up", action="store_true")
    update.add_argument("--notes", help="Notes, e.g. recruiter name or next step.")

    digest = subparsers.add_parser("digest", help="Show newly discovered shortlisted jobs.")
    digest.add_argument("--days", type=int, default=1)

    followups = subparsers.add_parser("follow-ups", help="Show overdue and upcoming follow-ups.")
    followups.add_argument("--days", type=int, default=7)

    export = subparsers.add_parser("export", help="Export saved jobs to CSV.")
    export.add_argument("--output", default="data/jobs_export.csv")
    export.add_argument("--shortlisted-only", action="store_true")

    return parser


def print_jobs(title, jobs):
    print(f"\n{title} ({len(jobs)})")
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
            f"First seen: {job['first_seen_at'][:10]} | "
            f"Last seen: {job['last_seen_at'][:10]} | "
            f"Seen in {job['scan_count']} scan(s)"
        )
        if job.get("follow_up_date"):
            print(f"   Follow-up: {job['follow_up_date']}")
        print(f"   {job['job_url']}")


def main():
    args = build_parser().parse_args()
    tracker = JobTracker()

    if args.command == "list":
        jobs = tracker.list_jobs(args.match, args.status, max(1, args.limit))
        print_jobs("SAVED JOBS", jobs)
    elif args.command == "update":
        for value, label in ((args.applied_at, "applied-at"), (args.follow_up, "follow-up")):
            if value:
                try:
                    date.fromisoformat(value)
                except ValueError:
                    raise SystemExit(f"{label} must use YYYY-MM-DD format.")
        found = tracker.update_application(
            args.url,
            args.status,
            applied_at=args.applied_at,
            follow_up_date=args.follow_up,
            notes=args.notes,
            clear_follow_up=args.clear_follow_up,
        )
        if not found:
            raise SystemExit("Job URL not found in the local tracker. Run a scan first.")
        print("Application record updated.")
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
        count = tracker.export_csv(args.output, args.shortlisted_only)
        print(f"Exported {count} jobs to {Path(args.output).resolve()}")


if __name__ == "__main__":
    main()
