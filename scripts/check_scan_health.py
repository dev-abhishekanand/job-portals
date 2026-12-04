"""Check discovery-scan health and alert when the pipeline goes stale.

Run manually or schedule it after the daily scan:

    python scripts\\check_scan_health.py

Exit code 1 means the pipeline needs attention, so Windows Task Scheduler or
any wrapper can react to it.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from tracking.scan_health import (  # noqa: E402
    DEFAULT_ALERT_LOG,
    DEFAULT_HEALTH_SNAPSHOT,
    DEFAULT_STALE_HOURS,
    append_alert,
    evaluate_scan_health,
    format_health_line,
    write_health_snapshot,
)
from tracking.store import JobTracker  # noqa: E402


def build_parser():
    parser = argparse.ArgumentParser(
        description="Check whether recent job-discovery scans are healthy."
    )
    parser.add_argument("--stale-hours", type=float, default=DEFAULT_STALE_HOURS)
    parser.add_argument("--lookback", type=int, default=10)
    parser.add_argument("--json", action="store_true", help="Print the full JSON verdict.")
    parser.add_argument(
        "--no-alert-log",
        action="store_true",
        help="Do not append to logs/scan_alerts.log.",
    )
    parser.add_argument(
        "--alert-log",
        default=str(DEFAULT_ALERT_LOG),
        help="Where unhealthy verdicts are appended.",
    )
    parser.add_argument(
        "--snapshot",
        default=str(DEFAULT_HEALTH_SNAPSHOT),
        help="Where the latest health verdict is written.",
    )
    return parser


def main(argv=None):
    args = build_parser().parse_args(argv)
    tracker = JobTracker()
    runs = tracker.recent_scan_runs(max(10, args.lookback))
    health = evaluate_scan_health(
        runs,
        failures=tracker.recent_scan_failures(200),
        stale_hours=args.stale_hours,
        lookback=args.lookback,
    )
    write_health_snapshot(health, args.snapshot)
    alert_path = None
    if not args.no_alert_log and health.get("alert"):
        alert_path = append_alert(health, path=args.alert_log)

    if args.json:
        print(json.dumps(health, indent=2, ensure_ascii=False, default=str))
    else:
        print(format_health_line(health))
        print(f"Recommendation: {health['recommendation']}")
        print(
            f"Runs checked: {health['total_runs']} | usable: "
            f"{health['good_runs']} | success rate: {health['success_rate']:.0%}"
        )
        if health.get("last_good_at"):
            print(f"Last usable scan: {health['last_good_at']}")
        failing = health.get("top_failing_companies") or []
        if failing:
            print("\nTop failing companies:")
            for item in failing[:5]:
                print(
                    f"- {item['company']}: {item['count']} failure(s) - "
                    f"{item['last_error']}"
                )
        if alert_path:
            print(f"\nAlert written to {alert_path}")
        if health.get("alert"):
            print("\nACTION NEEDED: discovery is not producing reliable results.")
        else:
            print("\nNo action needed.")

    return 1 if health.get("alert") else 0


if __name__ == "__main__":
    raise SystemExit(main())
