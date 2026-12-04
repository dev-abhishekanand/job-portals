"""Generate referral / recruiter outreach and track the follow-up cadence."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from application_assistant.auto_apply.settings import (  # noqa: E402
    DEFAULT_APPLICANT_PATH,
    DEFAULT_PROFILE_PATH,
    load_json,
)
from application_assistant.outreach import (  # noqa: E402
    CHANNELS,
    build_outreach,
)
from tracking.store import OUTREACH_STAGES, JobTracker  # noqa: E402


def _load_profiles():
    applicant = load_json(DEFAULT_APPLICANT_PATH, {})
    profile = load_json(DEFAULT_PROFILE_PATH, {})
    return profile, applicant


def _print_message(job, result, contact=None):
    print(f"\n=== {job.get('company') or 'Company'} - {job.get('title') or 'Role'} ===")
    if contact:
        print(
            f"Contact: {contact.get('contact_name') or 'unnamed'} "
            f"({contact.get('contact_role') or 'role unknown'}) | "
            f"channel: {result['channel']} | stage: {result['stage']}"
        )
    else:
        print(f"Channel: {result['channel']} | stage: {result['stage']}")
    if result.get("subject"):
        print(f"Subject: {result['subject']}")
    print("\nMessage:\n")
    print(result["message"])
    detail = f"\n({result['char_count']} characters"
    if result.get("limit"):
        status = "within" if result["within_limit"] else "OVER"
        detail += f"; {status} LinkedIn's {result['limit']}-character limit"
    detail += ")"
    print(detail)
    if result.get("next_stage"):
        print(
            f"Next stage: {result['next_stage']} in "
            f"{result['next_follow_up_days']} day(s)."
        )
    else:
        print("This is the final message in the cadence.")


def _build_from_row(job, row, profile, applicant):
    return build_outreach(
        job,
        profile,
        applicant,
        channel=row.get("channel") or "linkedin_message",
        stage=row.get("stage") or "initial",
        contact_name=row.get("contact_name") or "",
        contact_role=row.get("contact_role") or "",
    )


def build_parser():
    parser = argparse.ArgumentParser(
        description=(
            "Generate referral/recruiter messages and track a 3-4-7 day "
            "follow-up cadence. Nothing is sent automatically."
        )
    )
    parser.add_argument("--url", help="Tracked job URL to write outreach for.")
    parser.add_argument("--channel", choices=CHANNELS, default="linkedin_message")
    parser.add_argument("--stage", choices=OUTREACH_STAGES, default="initial")
    parser.add_argument("--contact-name", default="")
    parser.add_argument("--contact-role", default="")
    parser.add_argument("--contact-url", default="")
    parser.add_argument("--notes", default="")
    parser.add_argument("--json", action="store_true", help="Print machine-readable JSON.")
    parser.add_argument(
        "--save", action="store_true",
        help="Save a contact thread and schedule the first follow-up.",
    )

    actions = parser.add_mutually_exclusive_group()
    actions.add_argument("--list", action="store_true", help="List outreach threads.")
    actions.add_argument(
        "--due", action="store_true",
        help="Show due outreach and regenerate the next message.",
    )
    actions.add_argument("--sent", metavar="OUTREACH_ID", help="Mark the current stage sent.")
    actions.add_argument(
        "--close", metavar="OUTREACH_ID",
        help="Close a thread (use with --status).",
    )
    actions.add_argument("--history", metavar="OUTREACH_ID", help="Show sent-message history.")
    parser.add_argument("--due-days", type=int, default=7, help=argparse.SUPPRESS)
    parser.add_argument(
        "--status", choices=("replied", "closed", "paused"), default="replied"
    )
    return parser


def main(argv=None):
    parser = build_parser()
    args = parser.parse_args(argv)
    tracker = JobTracker()
    profile, applicant = _load_profiles()

    if args.list:
        rows = tracker.list_outreach(limit=200)
        if args.json:
            print(json.dumps(rows, indent=2, ensure_ascii=False, default=str))
            return 0
        if not rows:
            print("No outreach threads yet. Generate one with --url and --save.")
            return 0
        for row in rows:
            print(
                f"{row['outreach_id'][:8]} | {row['company']} - {row['title']} | "
                f"{row['contact_name'] or 'unnamed'} | {row['stage']} | "
                f"{row['status']} | due {row.get('next_follow_up') or '-'}"
            )
        return 0

    if args.due:
        rows = tracker.due_outreach(days=args.due_days)
        if args.json:
            print(json.dumps(rows, indent=2, ensure_ascii=False, default=str))
            return 0
        if not rows:
            print("No outreach due right now.")
            return 0
        for row in rows:
            result = _build_from_row(row, row, profile, applicant)
            _print_message(row, result, contact=row)
            print(f"Outreach ID: {row['outreach_id']}")
        print("\nAfter sending, run: python scripts\\outreach.py --sent <OUTREACH_ID>")
        return 0

    if args.sent:
        row = tracker.get_outreach(args.sent)
        if row is None:
            parser.error("Outreach ID not found.")
        result = _build_from_row(row, row, profile, applicant)
        outcome = tracker.record_outreach_sent(
            args.sent, message=result["message"], channel=row["channel"]
        )
        if args.json:
            print(json.dumps(outcome, indent=2, ensure_ascii=False, default=str))
            return 0
        print(
            f"Recorded {outcome['sent_stage']} message for "
            f"{row['company']} - {row['title']}."
        )
        if outcome["next_stage"]:
            print(
                f"Next: {outcome['next_stage']} on {outcome['next_follow_up']}. "
                f"Run --due then."
            )
        else:
            print("Cadence complete; thread closed.")
        return 0

    if args.close:
        if tracker.close_outreach(args.close, args.status):
            print(f"Outreach {args.close} marked {args.status}.")
            return 0
        parser.error("Outreach ID not found.")

    if args.history:
        events = tracker.outreach_history(args.history)
        if args.json:
            print(json.dumps(events, indent=2, ensure_ascii=False, default=str))
            return 0
        if not events:
            print("No messages sent on this thread yet.")
            return 0
        for event in events:
            print(
                f"{event['sent_at']} | {event['stage']} | {event['channel']}\n"
                f"{event['message']}\n"
            )
        return 0

    if not args.url:
        parser.error("Provide --url, or choose --list, --due, --sent, --close or --history.")

    job = tracker.get_job(args.url)
    if job is None:
        parser.error(
            "That job is not in the tracker. Add it on the dashboard first, "
            "then run outreach again."
        )

    result = build_outreach(
        job,
        profile,
        applicant,
        channel=args.channel,
        stage=args.stage,
        contact_name=args.contact_name,
        contact_role=args.contact_role,
    )
    if args.json:
        print(json.dumps(result, indent=2, ensure_ascii=False))
    else:
        _print_message(job, result)

    if args.save:
        contact = tracker.add_outreach(
            args.url,
            contact_name=args.contact_name,
            contact_role=args.contact_role,
            contact_url=args.contact_url,
            channel=args.channel,
            stage=args.stage,
            notes=args.notes,
        )
        if not args.json:
            print(
                f"\nSaved outreach thread {contact['outreach_id']}. "
                f"Send it manually, then run: python scripts\\outreach.py --sent "
                f"{contact['outreach_id']}"
            )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
