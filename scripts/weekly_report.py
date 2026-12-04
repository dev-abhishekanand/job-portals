"""Build and save the weekly job-search funnel report."""

from __future__ import annotations

import argparse
import json
import sys
from datetime import date
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from tracking.reports import build_weekly_report, render_markdown, write_weekly_report  # noqa: E402
from tracking.store import JobTracker  # noqa: E402


def build_parser():
    parser = argparse.ArgumentParser(
        description="Print a weekly funnel report and save it under data/reports/."
    )
    parser.add_argument("--days", type=int, default=7)
    parser.add_argument("--today", help="Override today's date (YYYY-MM-DD).")
    parser.add_argument("--json", action="store_true", help="Print JSON instead of Markdown.")
    parser.add_argument("--output", help="Markdown output path.")
    parser.add_argument("--no-save", action="store_true", help="Print only; do not write a file.")
    return parser


def main(argv=None):
    args = build_parser().parse_args(argv)
    today = date.fromisoformat(args.today) if args.today else None
    tracker = JobTracker()
    report = build_weekly_report(tracker, days=args.days, today=today)

    if args.json:
        print(json.dumps(report, indent=2, ensure_ascii=False, default=str))
        return 0

    markdown = render_markdown(report)
    print(markdown)
    if not args.no_save:
        output = Path(args.output) if args.output else (
            PROJECT_ROOT / "data" / "reports"
            / f"weekly-{report['window']['end']}.md"
        )
        write_weekly_report(report, output)
        print(f"Saved report: {output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
