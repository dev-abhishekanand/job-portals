from datetime import datetime, timedelta, timezone

from tracking.store import JobTracker


def make_item(source_id="abc", title="React Developer", status="strong", score=80):
    return {
        "job": {
            "source_id": source_id,
            "source": "greenhouse",
            "company": "Example Co",
            "title": title,
            "description": "React and TypeScript",
            "location": "Noida",
            "workplace_type": "Hybrid",
            "employment_type": "Full-time",
            "min_experience": 3,
            "max_experience": 5,
            "job_url": f"https://jobs.example.com/{source_id}",
            "published_at": "2026-11-30",
        },
        "result": {
            "status": status,
            "score": score,
            "matched_skills": ["React", "TypeScript"],
            "rejection_reasons": [],
            "match_reasons": ["Relevant title"],
        },
    }


def test_first_scan_marks_jobs_as_new_and_second_scan_updates_existing(tmp_path):
    tracker = JobTracker(tmp_path / "tracker.db")
    first = tracker.record_scan([make_item()], 1, 0, 1)
    second = tracker.record_scan([make_item(score=85)], 1, 0, 1)

    assert first["new_count"] == 1
    assert second["new_count"] == 0
    saved = tracker.list_jobs()
    assert len(saved) == 1
    assert saved[0]["score"] == 85
    assert saved[0]["scan_count"] == 2


def test_application_status_and_notes_survive_later_scans(tmp_path):
    tracker = JobTracker(tmp_path / "tracker.db")
    item = make_item()
    tracker.record_scan([item], 1, 0, 1)

    updated = tracker.update_application(
        item["job"]["job_url"],
        "interview",
        applied_at="2026-11-30",
        follow_up_date="2026-12-05",
        notes="Technical round scheduled",
    )
    tracker.record_scan([make_item(score=90)], 1, 0, 1)

    saved = tracker.list_jobs()[0]
    assert updated is True
    assert saved["application_status"] == "interview"
    assert saved["applied_at"] == "2026-11-30"
    assert saved["follow_up_date"] == "2026-12-05"
    assert saved["notes"] == "Technical round scheduled"


def test_jobs_without_stable_identity_are_skipped(tmp_path):
    tracker = JobTracker(tmp_path / "tracker.db")
    item = make_item()
    item["job"]["source_id"] = ""
    item["job"]["job_url"] = ""
    result = tracker.record_scan([item], 1, 0, 1)

    assert result["new_count"] == 0
    assert result["skipped_jobs"] == 1
    assert tracker.list_jobs() == []


def test_partial_scan_is_recorded_as_partial(tmp_path):
    tracker = JobTracker(tmp_path / "tracker.db")
    result = tracker.record_scan([make_item()], 3, 1, 1)

    assert result["scan_status"] == "partial"
    assert result["new_count"] == 1


def test_list_can_filter_by_match_and_application_status(tmp_path):
    tracker = JobTracker(tmp_path / "tracker.db")
    tracker.record_scan(
        [
            make_item("a", title="React Developer", status="strong"),
            make_item("b", title="Frontend Developer", status="potential"),
        ],
        1, 0, 2,
    )
    tracker.update_application("https://jobs.example.com/a", "applied")

    assert len(tracker.list_jobs(match_status="potential")) == 1
    assert len(tracker.list_jobs(application_status="applied")) == 1


def test_csv_export_writes_saved_jobs(tmp_path):
    tracker = JobTracker(tmp_path / "tracker.db")
    tracker.record_scan([make_item()], 1, 0, 1)
    output = tmp_path / "exports" / "jobs.csv"

    count = tracker.export_csv(output, shortlisted_only=True)

    assert count == 1
    assert "React Developer" in output.read_text(encoding="utf-8-sig")


def test_new_matches_digest_separates_strong_and_potential(tmp_path):
    tracker = JobTracker(tmp_path / "tracker.db")
    tracker.record_scan(
        [make_item("a", status="strong"), make_item("b", status="potential")],
        1, 0, 2,
    )

    digest = tracker.new_matches(days=1)

    assert len(digest["strong"]) == 1
    assert len(digest["potential"]) == 1


def test_follow_up_reminders_include_due_dates(tmp_path):
    tracker = JobTracker(tmp_path / "tracker.db")
    item = make_item()
    tracker.record_scan([item], 1, 0, 1)
    follow_up = (datetime.now(timezone.utc).date() + timedelta(days=1)).isoformat()
    tracker.update_application(
        item["job"]["job_url"],
        "applied",
        follow_up_date=follow_up,
    )

    reminders = tracker.upcoming_follow_ups(days=7)

    assert len(reminders) == 1
    assert reminders[0]["follow_up_date"] == follow_up


def test_disappeared_job_remains_in_history(tmp_path):
    tracker = JobTracker(tmp_path / "tracker.db")
    tracker.record_scan([make_item()], 1, 0, 1)
    tracker.record_scan([], 1, 0, 0)

    saved = tracker.list_jobs()

    assert len(saved) == 1
    assert saved[0]["title"] == "React Developer"
    assert saved[0]["scan_count"] == 1


def test_invalid_application_status_is_rejected(tmp_path):
    tracker = JobTracker(tmp_path / "tracker.db")
    item = make_item()
    tracker.record_scan([item], 1, 0, 1)

    try:
        tracker.update_application(item["job"]["job_url"], "maybe")
    except ValueError as error:
        assert "Invalid status" in str(error)
    else:
        raise AssertionError("Invalid application status should raise ValueError")


def test_manual_job_can_be_added_and_tracked_without_a_scan(tmp_path):
    tracker = JobTracker(tmp_path / "tracker.db")
    added = tracker.add_manual_job(
        "Acme", "React Developer", "https://careers.acme.example/jobs/123",
        location="Noida", source="company-careers",
    )
    assert added is True
    assert tracker.add_manual_job(
        "Acme", "React Developer", "https://careers.acme.example/jobs/123"
    ) is False
    assert tracker.update_application(
        "https://careers.acme.example/jobs/123", "applied",
        applied_via="Company career page", recruiter="Recruiter A",
        resume_version="frontend-v3.pdf",
    ) is True
    saved = tracker.list_applications()[0]
    assert saved["company"] == "Acme"
    assert saved["application_status"] == "applied"
    assert saved["applied_at"]
    assert saved["applied_via"] == "Company career page"
    assert saved["recruiter"] == "Recruiter A"
    assert saved["resume_version"] == "frontend-v3.pdf"


def test_application_status_changes_are_audited(tmp_path):
    tracker = JobTracker(tmp_path / "tracker.db")
    item = make_item()
    tracker.record_scan([item], 1, 0, 1)
    tracker.update_application(
        item["job"]["job_url"], "applied", applied_at="2026-11-30",
        notes="Submitted application",
    )
    tracker.update_application(
        item["job"]["job_url"], "assessment", notes="Online assessment received",
    )
    history = tracker.application_history(item["job"]["job_url"])
    assert [event["status"] for event in history] == ["applied", "assessment"]
    assert history[0]["applied_at"] == "2026-11-30"
    assert history[1]["notes"] == "Online assessment received"


def test_application_dashboard_counts_pipeline_and_due_followups(tmp_path):
    tracker = JobTracker(tmp_path / "tracker.db")
    a = make_item("a", title="React Developer")
    b = make_item("b", title="Frontend Developer")
    tracker.record_scan([a, b], 1, 0, 2)
    tracker.update_application(a["job"]["job_url"], "applied")
    tracker.update_application(b["job"]["job_url"], "interview")
    dashboard = tracker.application_dashboard()
    assert dashboard["total_applications"] == 2
    assert dashboard["by_status"]["applied"] == 1
    assert dashboard["by_status"]["interview"] == 1


def test_application_export_contains_only_applied_pipeline(tmp_path):
    tracker = JobTracker(tmp_path / "tracker.db")
    item = make_item()
    tracker.record_scan([item], 1, 0, 1)
    tracker.update_application(
        item["job"]["job_url"], "applied", applied_via="Referral",
        application_id="REQ-123",
    )
    output = tmp_path / "applications.csv"
    assert tracker.export_applications_csv(output) == 1
    exported = output.read_text(encoding="utf-8-sig")
    assert "REQ-123" in exported
    assert "Referral" in exported
    assert "React Developer" in exported



def test_application_history_preserves_all_application_metadata(tmp_path):
    tracker = JobTracker(tmp_path / "tracker.db")
    item = make_item()
    tracker.record_scan([item], 1, 0, 1)

    tracker.update_application(
        item["job"]["job_url"], "applied",
        applied_at="2026-11-30", follow_up_date="2026-12-07",
        notes="Submitted", applied_via="Company site",
        application_id="REQ-42", recruiter="Recruiter A",
        resume_version="frontend-v3.pdf",
    )
    tracker.update_application(
        item["job"]["job_url"], "interview",
        notes="Technical interview scheduled",
    )

    history = tracker.application_history(item["job"]["job_url"])
    assert history[0]["applied_via"] == "Company site"
    assert history[0]["application_id"] == "REQ-42"
    assert history[0]["recruiter"] == "Recruiter A"
    assert history[0]["resume_version"] == "frontend-v3.pdf"
    assert history[1]["recruiter"] == "Recruiter A"
    assert history[1]["notes"] == "Technical interview scheduled"


def test_existing_application_events_table_is_migrated(tmp_path):
    import sqlite3

    db_path = tmp_path / "legacy.db"
    with sqlite3.connect(db_path) as connection:
        connection.execute(
            """CREATE TABLE application_events (
                event_id TEXT PRIMARY KEY,
                identity_key TEXT NOT NULL,
                status TEXT NOT NULL,
                changed_at TEXT NOT NULL,
                applied_at TEXT,
                follow_up_date TEXT,
                notes TEXT NOT NULL DEFAULT ''
            )"""
        )

    JobTracker(db_path)

    with sqlite3.connect(db_path) as connection:
        columns = {
            row[1] for row in connection.execute(
                "PRAGMA table_info(application_events)"
            )
        }
    assert {"applied_via", "application_id", "recruiter", "resume_version"} <= columns


def test_scan_failure_details_are_persisted(tmp_path):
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

    run = tracker.recent_scan_runs(1)[0]
    failures = tracker.recent_scan_failures(10)

    assert run["scan_status"] == "failed"
    assert {item["company"] for item in failures} == {"Acme", "Beta"}
    assert failures[0]["error"]
    assert failures[0]["attempts"] in (2, 3)


def test_applied_status_propagates_to_same_role_on_another_board(tmp_path):
    tracker = JobTracker(tmp_path / "tracker.db")
    first = make_item("a", title="React Developer")
    duplicate = make_item("b", title="React Developer")
    tracker.record_scan([first, duplicate], 1, 0, 2)

    tracker.update_application(first["job"]["job_url"], "applied")

    applied = tracker.list_jobs(application_status="applied")
    assert len(applied) == 2
    assert {job["source_id"] for job in applied} == {"a", "b"}

