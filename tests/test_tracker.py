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
        [make_item("a", status="strong"), make_item("b", status="potential")],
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
