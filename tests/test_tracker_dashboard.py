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


def test_dashboard_search_and_status_filter(tmp_path):
    tracker = JobTracker(tmp_path / "tracker.db")
    tracker.add_manual_job("Acme", "React Developer", "https://example.com/react")
    tracker.add_manual_job("Beta", "Python Developer", "https://example.com/python")
    tracker.update_application("https://example.com/react", "interview")

    page = render_page(tracker, "token", search="react", status="interview")

    assert "React Developer" in page
    assert "Python Developer" not in page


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
