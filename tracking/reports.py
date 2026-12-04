"""Weekly funnel report for the job-search pipeline.

The report turns raw tracker rows into a small set of decisions: did discovery
work, did applications go out, did anyone respond, and what should be done
next week. It is read-only and uses the same local SQLite database.
"""

from __future__ import annotations

from collections import Counter
from datetime import date, datetime, timedelta, timezone

from tracking.scan_health import evaluate_scan_health, format_health_line, parse_timestamp

RESPONSE_STATUSES = ("assessment", "interview", "offer", "rejected")


def _as_date(value) -> date | None:
    if not value:
        return None
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    try:
        return date.fromisoformat(str(value)[:10])
    except ValueError:
        return None


def _rate(numerator: int, denominator: int) -> float | None:
    return round(numerator / denominator, 3) if denominator else None


def _top_pairs(rows, left, right, limit=5):
    counts = Counter(
        (str(row.get(left) or ""), str(row.get(right) or ""))
        for row in rows
        if row.get(left)
    )
    return [
        {"label": f"{company} - {role}", "count": count}
        for (company, role), count in counts.most_common(limit)
    ]


def build_weekly_report(tracker, *, days: int = 7, today: date | None = None) -> dict:
    """Build a decision-oriented report for the last ``days`` calendar days."""
    days = max(1, int(days))
    if today is None:
        today = datetime.now(timezone.utc).date()
    elif isinstance(today, datetime):
        today = today.date()
    start = today - timedelta(days=days - 1)
    end = today
    start_iso = f"{start.isoformat()}T00:00:00+00:00"
    end_iso = f"{(end + timedelta(days=1)).isoformat()}T00:00:00+00:00"

    runs = []
    for run in tracker.recent_scan_runs(100):
        stamp = parse_timestamp(run.get("completed_at") or run.get("started_at"))
        if stamp and start <= stamp.date() <= end:
            runs.append(run)

    failures = tracker.recent_scan_failures(200)
    health = evaluate_scan_health(runs, failures=failures, lookback=max(days, 10))

    applications = [
        application for application in tracker.list_applications(limit=1_000_000)
        if (applied := _as_date(application.get("applied_at")))
        and start <= applied <= end
    ]
    applied_keys = {str(item.get("identity_key") or "") for item in applications}

    events = tracker.application_events_between(start_iso, end_iso)
    response_events = [
        event for event in events
        if str(event.get("status")) in RESPONSE_STATUSES
    ]
    response_keys = {str(event.get("identity_key") or "") for event in response_events}
    interview_keys = {
        str(event.get("identity_key") or "") for event in response_events
        if event.get("status") == "interview"
    }
    offer_keys = {
        str(event.get("identity_key") or "") for event in response_events
        if event.get("status") == "offer"
    }
    rejection_keys = {
        str(event.get("identity_key") or "") for event in response_events
        if event.get("status") == "rejected"
    }

    dashboard = tracker.application_dashboard()
    follow_ups = tracker.upcoming_follow_ups(7)
    due_outreach = tracker.due_outreach(days=7)
    outreach_sent = tracker.outreach_events_between(start.isoformat(), (end + timedelta(days=1)).isoformat())

    discovered = sum(int(run.get("new_jobs") or 0) for run in runs)
    fetched = sum(int(run.get("fetched_jobs") or 0) for run in runs)
    fetch_failures = sum(int(run.get("fetch_failures") or 0) for run in runs)

    responses_in_cohort = len(response_keys & applied_keys)
    interviews_in_cohort = len(interview_keys & applied_keys)
    offers_in_cohort = len(offer_keys & applied_keys)
    response_rate = _rate(responses_in_cohort, len(applications))
    interview_rate = _rate(interviews_in_cohort, len(applications))
    offer_rate = _rate(offers_in_cohort, len(applications))

    recommendations = []
    if health["alert"]:
        recommendations.append(
            f"Fix discovery first: {health['message']} {health['recommendation']}"
        )
    if not applications:
        recommendations.append(
            "No applications were logged this week. Run the auto-apply dry run, "
            "review the shortlist, and submit at least 10 targeted applications."
        )
    elif len(applications) < 10:
        recommendations.append(
            f"You logged {len(applications)} application(s) this week. "
            "Aim for 10-15 high-relevance applications or referrals."
        )
    if applications and response_rate is not None and response_rate < 0.1:
        recommendations.append(
            f"Response rate is {response_rate:.0%}. Shift effort toward referrals "
            "and tailor the resume to each job description before applying."
        )
    if not outreach_sent:
        recommendations.append(
            "No referral or recruiter outreach was sent this week. Referrals are "
            "the highest-leverage channel at your experience level."
        )
    if dashboard.get("due_follow_ups"):
        recommendations.append(
            f"{dashboard['due_follow_ups']} follow-up(s) are due. Send them using "
            "the outreach cadence before applying to new roles."
        )
    if not recommendations:
        recommendations.append(
            "Pipeline is steady. Keep the daily scan running, maintain the "
            "application volume, and protect time for interview preparation."
        )

    return {
        "window": {"start": start.isoformat(), "end": end.isoformat(), "days": days},
        "scans": {
            "runs": len(runs),
            "fetched_jobs": fetched,
            "new_jobs": discovered,
            "fetch_failures": fetch_failures,
            "health": health,
        },
        "applications": len(applications),
        "responses_received": len(response_keys),
        "interviews": len(interview_keys),
        "offers": len(offer_keys),
        "rejections": len(rejection_keys),
        "response_rate": response_rate,
        "interview_rate": interview_rate,
        "offer_rate": offer_rate,
        "pipeline": dashboard["by_status"],
        "follow_ups_due": dashboard.get("due_follow_ups", 0),
        "follow_ups_upcoming": len(follow_ups),
        "outreach_due": len(due_outreach),
        "outreach_sent": len(outreach_sent),
        "top_applications": _top_pairs(applications, "company", "title"),
        "top_failing_companies": health.get("top_failing_companies", [])[:5],
        "recommendations": recommendations,
    }


def render_markdown(report: dict) -> str:
    window = report["window"]
    scans = report["scans"]
    health = scans["health"]

    def percent(value):
        return "n/a" if value is None else f"{value:.0%}"

    lines = [
        f"# Weekly job-search report - {window['start']} to {window['end']}",
        "",
        "## Funnel",
        "",
        "| Metric | This week |",
        "| --- | ---: |",
        f"| Applications submitted | {report['applications']} |",
        f"| Responses received | {report['responses_received']} |",
        f"| Interviews | {report['interviews']} |",
        f"| Offers | {report['offers']} |",
        f"| Rejections | {report['rejections']} |",
        f"| Response rate (this week's applications) | {percent(report['response_rate'])} |",
        f"| Interview rate (this week's applications) | {percent(report['interview_rate'])} |",
        f"| Follow-ups due | {report['follow_ups_due']} |",
        f"| Referral/outreach messages sent | {report['outreach_sent']} |",
        "",
        "## Discovery health",
        "",
        f"- {format_health_line(health)}",
        f"- Runs this week: {scans['runs']} | fetched jobs: {scans['fetched_jobs']} "
        f"| new jobs: {scans['new_jobs']} | fetch failures: {scans['fetch_failures']}",
        f"- Recommendation: {health['recommendation']}",
        "",
        "## Pipeline snapshot",
        "",
    ]
    for status, count in report["pipeline"].items():
        if status == "not_applied":
            continue
        lines.append(f"- {status.replace('_', ' ').title()}: {count}")

    if report["top_applications"]:
        lines.extend([
            "",
            "## Applications this week",
            "",
        ])
        for item in report["top_applications"]:
            lines.append(f"- {item['label']}")

    if report["top_failing_companies"]:
        lines.extend([
            "",
            "## Companies failing to return jobs",
            "",
        ])
        for item in report["top_failing_companies"]:
            error = f" - {item['last_error']}" if item.get("last_error") else ""
            lines.append(
                f"- {item['company']} ({item['count']} failure(s)){error}"
            )

    lines.extend([
        "",
        "## Recommended next actions",
        "",
    ])
    for recommendation in report["recommendations"]:
        lines.append(f"- {recommendation}")
    lines.append("")
    return "\n".join(lines)


def write_weekly_report(report: dict, path) -> None:
    from pathlib import Path

    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(render_markdown(report), encoding="utf-8")
