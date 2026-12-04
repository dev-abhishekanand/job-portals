from datetime import date

from scripts.tracker_dashboard import render_page
from tracking.store import JobTracker


def test_dashboard_renders_pipeline_and_saved_job(tmp_path):
    tracker = JobTracker(tmp_path / "tracker.db")
    tracker.add_manual_job(
        "Acme", "React Developer", "https://careers.acme.example/jobs/1",
        location="Noida",
    )
    tracker.update_application(
        "https://careers.acme.example/jobs/1", "applied",
        applied_at="2026-11-30", follow_up_date="2026-12-07",
        notes="Confirmation received",
    )

    page = render_page(tracker, "test-session-token")

    assert "My Job Tracker" in page
    assert "Total applications</span><strong>1" in page
    assert "React Developer" in page
    assert "Acme" in page
    assert "Confirmation received" in page
    assert 'name="token" value="test-session-token"' in page
    assert "Export applications CSV" in page
    assert "Run job scanner in Command Prompt" in page
    assert "Applied applications (1)" in page
    assert "No applications recorded yet" not in page
    assert "Follow-ups due / coming up" in page
    assert "Latest discovery runs" in page


def test_dashboard_search_and_status_filter(tmp_path):
    tracker = JobTracker(tmp_path / "tracker.db")
    tracker.add_manual_job("Acme", "React Developer", "https://example.com/react")
    tracker.add_manual_job("Beta", "Python Developer", "https://example.com/python")
    tracker.update_application("https://example.com/react", "interview")

    page = render_page(tracker, "token", search="react", status="interview")

    assert "React Developer" in page
    assert "Python Developer" not in page


def test_dashboard_shows_match_reasons_and_application_actions(tmp_path):
    tracker = JobTracker(tmp_path / "tracker.db")
    tracker.add_manual_job(
        "Acme", "Frontend Engineer", "https://example.com/frontend",
        location="Noida", description="React, TypeScript and Next.js",
    )
    page = render_page(tracker, "token")

    assert "Why this job matched / what to check" in page
    assert "Matched skills:" in page
    assert "Description preview:" in page
    assert 'action="/prepare"' in page
    assert 'action="/scan"' in page


def test_dashboard_escapes_untrusted_job_content(tmp_path):
    tracker = JobTracker(tmp_path / "tracker.db")
    tracker.add_manual_job(
        "<script>alert(1)</script>", "React <img src=x>",
        "https://example.com/job",
    )

    page = render_page(tracker, "token")

    assert "<script>alert(1)</script>" not in page
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in page
    assert "&lt;img src=x&gt;" in page


def test_recent_scan_runs_are_available_for_dashboard(tmp_path):
    tracker = JobTracker(tmp_path / "tracker.db")
    tracker.add_manual_job("Acme", "React Developer", "https://example.com/react")

    scans = tracker.recent_scan_runs(5)

    assert len(scans) == 1
    assert scans[0]["scan_status"] == "manual"
    assert scans[0]["new_jobs"] == 1



def test_dashboard_can_filter_strong_and_potential_matches(tmp_path):
    tracker = JobTracker(tmp_path / "tracker.db")
    def item(source_id, match_status):
        return {
            "job": {
                "source_id": source_id, "source": "greenhouse",
                "company": "Acme", "title": f"React Developer {match_status}",
                "description": "React and TypeScript", "location": "Noida",
                "workplace_type": "Hybrid", "employment_type": "Full-time",
                "min_experience": 3, "max_experience": 5,
                "job_url": f"https://example.com/{source_id}",
                "published_at": "2026-11-30",
            },
            "result": {
                "status": match_status, "score": 80,
                "matched_skills": ["React", "TypeScript"],
                "rejection_reasons": [], "match_reasons": ["Relevant title"],
            },
        }

    tracker.record_scan(
        [item("strong-role", "strong"), item("potential-role", "potential")],
        companies_scanned=1, fetch_failures=0, fetched_jobs=2,
    )

    page = render_page(tracker, "token", match="strong")

    assert "React Developer strong" in page
    assert "React Developer potential" not in page
    assert "Potential matches" in page
    assert 'value="strong" selected' in page


def test_dashboard_paginates_jobs_and_preserves_filters(tmp_path):
    tracker = JobTracker(tmp_path / "tracker.db")
    items = []
    for index in range(51):
        items.append({
            "job": {
                "source_id": f"role-{index}", "source": "greenhouse",
                "company": "Acme", "title": f"React Developer {index:02d}",
                "description": "React and TypeScript", "location": "Noida",
                "workplace_type": "Remote", "employment_type": "Full-time",
                "min_experience": 3, "max_experience": 5,
                "job_url": f"https://example.com/role-{index}",
                "published_at": "2026-11-30",
            },
            "result": {
                "status": "strong", "score": 90 - (index % 10),
                "matched_skills": ["React"], "rejection_reasons": [],
                "match_reasons": ["Relevant title"],
            },
        })
    tracker.record_scan(
        items, companies_scanned=1, fetch_failures=0, fetched_jobs=51,
    )

    first_page = render_page(tracker, "token", search="React", match="strong")
    second_page = render_page(
        tracker, "token", search="React", match="strong", page_number=2,
    )

    assert "Showing 1–50 of 51 jobs" in first_page
    assert "Page 1 of 2" in first_page
    assert "Showing 51–51 of 51 jobs" in second_page
    assert "Page 2 of 2" in second_page
    assert "q=React&status=not_applied&match=strong&page=2" in first_page
    assert "React Developer" in second_page


def test_bulk_application_histories_returns_events_grouped_by_job(tmp_path):
    tracker = JobTracker(tmp_path / "tracker.db")
    tracker.add_manual_job("Acme", "React Developer", "https://example.com/react")
    tracker.add_manual_job("Beta", "Frontend Developer", "https://example.com/frontend")
    tracker.update_application(
        "https://example.com/react", "applied", notes="Applied successfully",
    )
    jobs = tracker.list_jobs(limit=10)
    keys = [job["identity_key"] for job in jobs]

    histories = tracker.application_histories(keys)

    assert len(histories) == 2
    assert len(histories["url:https://example.com/react"]) == 1
    assert histories["url:https://example.com/react"][0]["notes"] == "Applied successfully"
    assert histories["url:https://example.com/frontend"] == []
    assert tracker.application_histories([]) == {}



def test_dashboard_shows_daily_priority_shortlist(tmp_path):
    tracker = JobTracker(tmp_path / "tracker.db")
    tracker.add_manual_job(
        "Acme", "React Developer", "https://example.com/react",
        location="Noida", description="React and TypeScript",
    )

    page = render_page(tracker, "token")

    assert "Today's priority shortlist" in page
    assert "Only jobs with a verified source posting date" in page
    assert "No un-applied strong or potential matches yet" in page


def test_dashboard_defaults_to_unapplied_jobs_and_keeps_applied_jobs_separate(tmp_path):
    tracker = JobTracker(tmp_path / "tracker.db")
    tracker.add_manual_job(
        "Acme", "React Developer — Applied",
        "https://example.com/applied",
    )
    tracker.add_manual_job(
        "Beta", "Frontend Developer — Not Applied",
        "https://example.com/not-applied",
    )
    tracker.update_application(
        "https://example.com/applied", "applied",
        applied_at="2026-12-01", follow_up_date="2026-12-08",
        application_id="APP-123", notes="Confirmation received",
    )

    page = render_page(tracker, "token")

    table_start = page.index('<div class="table-wrap">')
    table_end = page.index("</div>", table_start)
    active_jobs_table = page[table_start:table_end]

    assert "Frontend Developer — Not Applied" in active_jobs_table
    assert "React Developer — Applied" not in active_jobs_table
    assert 'name="status"><option value="all">All application statuses</option><option value="not_applied" selected>Not applied</option>' in page
    assert "Applied applications (1)" in page
    assert "React Developer — Applied" in page
    assert "2026-12-08" in page
    assert "APP-123" in page
    assert "Confirmation received" in page


def test_dashboard_can_explicitly_show_all_application_statuses(tmp_path):
    tracker = JobTracker(tmp_path / "tracker.db")
    tracker.add_manual_job("Acme", "Applied React Role", "https://example.com/applied")
    tracker.add_manual_job("Beta", "Open React Role", "https://example.com/open")
    tracker.update_application("https://example.com/applied", "applied")

    page = render_page(tracker, "token", status="all")

    table_start = page.index("<table>")
    table_end = page.index("</table>", table_start) + len("</table>")
    active_jobs_table = page[table_start:table_end]
    assert "Applied React Role" in active_jobs_table
    assert "Open React Role" in active_jobs_table



def test_dashboard_renders_gmail_review_panel(tmp_path):
    tracker = JobTracker(tmp_path / "tracker.db")

    page = render_page(tracker, "gmail-test-token")

    assert "Gmail job-email review" in page
    assert "read-only" in page
    assert "Connect Gmail (read-only)" in page
    assert "Nothing changes automatically" in page


def test_dashboard_renders_scan_health_outreach_and_weekly_panels(tmp_path):
    tracker = JobTracker(tmp_path / "tracker.db")

    page = render_page(tracker, "token")

    assert "Scan health" in page
    assert "This week&#x27;s funnel" in page or "This week's funnel" in page
    assert "Outreach &amp; referral cadence" in page
    assert "Download Markdown report" in page
    assert "Scan health: Idle" in page


def test_dashboard_shows_failing_scan_health_and_failure_details(tmp_path):
    tracker = JobTracker(tmp_path / "tracker.db")
    tracker.record_scan(
        [],
        companies_scanned=2,
        fetch_failures=2,
        fetched_jobs=0,
        fetch_failure_details=[
            {"company": "Acme", "ats": "greenhouse", "error": "HTTP 503", "attempts": 3},
            {"company": "Beta", "ats": "lever", "error": "timed out", "attempts": 2},
        ],
    )

    page = render_page(tracker, "token")

    assert "Scan health: Failing" in page
    assert "Acme" in page
    assert "HTTP 503" in page
    assert "ACTION NEEDED" not in page


def test_dashboard_lists_due_outreach_with_mark_sent_action(tmp_path):
    tracker = JobTracker(tmp_path / "tracker.db")
    tracker.add_manual_job(
        "Acme", "React Developer", "https://example.com/react", location="Noida"
    )
    contact = tracker.add_outreach(
        "https://example.com/react",
        contact_name="Jane Doe",
        contact_role="Engineering Manager",
        next_follow_up=date.today().isoformat(),
    )

    page = render_page(tracker, "token")

    assert "Jane Doe" in page
    assert "Engineering Manager" in page
    assert "Mark sent" in page
    assert contact["outreach_id"] in page
    assert 'action="/outreach-sent"' in page


def test_dashboard_weekly_funnel_counts_this_weeks_application(tmp_path):
    tracker = JobTracker(tmp_path / "tracker.db")
    tracker.add_manual_job("Acme", "React Developer", "https://example.com/react")
    tracker.update_application(
        "https://example.com/react", "applied",
        applied_at=date.today().isoformat(),
    )

    page = render_page(tracker, "token", status="all")

    assert "This week's funnel" in page
    assert "Response rate" in page
    assert "Recommended next actions" in page

