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
    assert "Prepare application" in page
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
