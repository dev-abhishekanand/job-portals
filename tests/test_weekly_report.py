from datetime import datetime, timedelta, timezone

from tracking.reports import build_weekly_report, render_markdown, write_weekly_report
from tracking.store import JobTracker


def make_item(source_id, title, status="strong"):
    return {
        "job": {
            "source_id": source_id,
            "source": "greenhouse",
            "company": "Acme",
            "title": title,
            "description": "React and TypeScript",
            "location": "Noida",
            "workplace_type": "Hybrid",
            "employment_type": "Full-time",
            "min_experience": 3,
            "max_experience": 5,
            "job_url": f"https://jobs.example.com/{source_id}",
            "published_at": datetime.now(timezone.utc).date().isoformat(),
        },
        "result": {
            "status": status,
            "score": 80,
            "matched_skills": ["React", "TypeScript"],
            "rejection_reasons": [],
            "match_reasons": ["Relevant title"],
        },
    }


def test_weekly_report_summarises_the_funnel(tmp_path):
    today = datetime.now(timezone.utc).date()
    tracker = JobTracker(tmp_path / "tracker.db")
    in_window = make_item("a", "React Developer")
    older = make_item("b", "Frontend Engineer")
    tracker.record_scan([in_window, older], 2, 0, 2)

    tracker.update_application(
        in_window["job"]["job_url"], "applied",
        applied_at=today.isoformat(),
        follow_up_date=today.isoformat(),
    )
    tracker.update_application(
        older["job"]["job_url"], "applied",
        applied_at=(today - timedelta(days=30)).isoformat(),
    )
    tracker.update_application(in_window["job"]["job_url"], "interview")

    contact = tracker.add_outreach(
        in_window["job"]["job_url"],
        contact_name="Jane Doe",
        contact_role="Recruiter",
        next_follow_up=today.isoformat(),
    )
    tracker.record_outreach_sent(
        contact["outreach_id"], message="Initial note", sent_at=today.isoformat()
    )

    report = build_weekly_report(tracker, days=7, today=today)

    assert report["applications"] == 1
    assert report["responses_received"] >= 1
    assert report["interviews"] >= 1
    assert report["response_rate"] == 1.0
    assert report["scans"]["runs"] == 1
    assert report["scans"]["new_jobs"] == 2
    assert report["outreach_sent"] == 1
    assert report["follow_ups_due"] >= 1
    assert any("10-15" in item for item in report["recommendations"])


def test_weekly_report_flags_unhealthy_discovery_first(tmp_path):
    today = datetime.now(timezone.utc).date()
    tracker = JobTracker(tmp_path / "tracker.db")
    tracker.record_scan(
        [],
        companies_scanned=3,
        fetch_failures=3,
        fetched_jobs=0,
        fetch_failure_details=[
            {"company": "Acme", "ats": "greenhouse", "error": "HTTP 503", "attempts": 3},
            {"company": "Beta", "ats": "lever", "error": "timeout", "attempts": 3},
            {"company": "Gamma", "ats": "ashby", "error": "HTTP 404", "attempts": 1},
        ],
    )

    report = build_weekly_report(tracker, days=7, today=today)

    assert report["scans"]["health"]["state"] == "failing"
    assert report["recommendations"][0].startswith("Fix discovery first")
    markdown = render_markdown(report)
    assert "Companies failing to return jobs" in markdown
    assert "Acme" in markdown


def test_weekly_report_handles_an_empty_week(tmp_path):
    tracker = JobTracker(tmp_path / "tracker.db")

    report = build_weekly_report(
        tracker, days=7, today=datetime.now(timezone.utc).date()
    )

    assert report["applications"] == 0
    assert report["response_rate"] is None
    assert any("No applications were logged" in item for item in report["recommendations"])


def test_markdown_report_contains_expected_sections_and_can_be_saved(tmp_path):
    tracker = JobTracker(tmp_path / "tracker.db")
    tracker.record_scan([make_item("a", "React Developer")], 1, 0, 1)
    report = build_weekly_report(
        tracker, days=7, today=datetime.now(timezone.utc).date()
    )

    markdown = render_markdown(report)
    output = tmp_path / "reports" / "weekly.md"
    write_weekly_report(report, output)

    assert "# Weekly job-search report" in markdown
    assert "## Funnel" in markdown
    assert "Applications submitted" in markdown
    assert "## Discovery health" in markdown
    assert "## Recommended next actions" in markdown
    assert output.read_text(encoding="utf-8") == markdown
