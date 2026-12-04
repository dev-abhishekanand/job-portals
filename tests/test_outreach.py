from datetime import date

import pytest

from application_assistant.outreach import (
    LINKEDIN_CONNECTION_LIMIT,
    build_outreach,
    next_follow_up_date,
)
from tracking.store import JobTracker

JOB = {
    "company": "Acme",
    "title": "Senior Frontend Engineer",
    "location": "Noida",
    "job_url": "https://jobs.example.com/frontend",
}
PROFILE = {
    "skills": ["React", "TypeScript", "Next.js", "Node.js"],
    "candidate": {"experience_years": 3.5},
}
APPLICANT = {
    "first_name": "Abhi",
    "full_name": "Abhi Example",
    "experience_years": 3.5,
    "portfolio_url": "https://portfolio.example",
    "linkedin_url": "https://linkedin.com/in/example",
}


def test_linkedin_connection_note_respects_character_limit_and_uses_profile():
    result = build_outreach(
        JOB, PROFILE, APPLICANT,
        channel="linkedin_connection",
        contact_name="Jane Doe",
    )

    assert result["within_limit"] is True
    assert result["char_count"] <= LINKEDIN_CONNECTION_LIMIT
    assert "Jane" in result["message"]
    assert "Abhi" in result["message"]
    assert "React" in result["message"]
    assert result["next_stage"] == "follow_up_1"
    assert result["next_follow_up_days"] == 3


def test_email_has_a_subject_and_mentions_the_role_and_company():
    result = build_outreach(
        JOB, PROFILE, APPLICANT,
        channel="email",
        contact_name="Jane Doe",
        contact_role="Technical Recruiter",
    )

    assert result["subject"] == "Quick question about the Senior Frontend Engineer role at Acme"
    assert "Senior Frontend Engineer" in result["message"]
    assert "Acme" in result["message"]
    assert "hiring process" in result["message"]


def test_referral_and_follow_up_stages_have_distinct_copy():
    referral = build_outreach(
        JOB, PROFILE, APPLICANT,
        channel="referral",
        stage="initial",
        contact_name="Jane Doe",
    )
    follow_up = build_outreach(
        JOB, PROFILE, APPLICANT,
        channel="referral",
        stage="follow_up_1",
        contact_name="Jane Doe",
    )
    final = build_outreach(
        JOB, PROFILE, APPLICANT,
        channel="linkedin_message",
        stage="final",
        contact_name="Jane Doe",
    )

    assert "referring me" in referral["message"]
    assert "Following up" in follow_up["message"]
    assert "stop following up" in final["message"]
    assert "Following up on my earlier note" not in final["message"]


def test_invalid_channel_or_stage_is_rejected():
    with pytest.raises(ValueError, match="Invalid channel"):
        build_outreach(JOB, PROFILE, APPLICANT, channel="carrier_pigeon")
    with pytest.raises(ValueError, match="Invalid stage"):
        build_outreach(JOB, PROFILE, APPLICANT, stage="day_99")


def test_next_follow_up_date_uses_the_cadence():
    sent = date(2026, 12, 4)

    assert next_follow_up_date("initial", sent) == "2026-12-07"
    assert next_follow_up_date("follow_up_1", sent) == "2026-12-08"
    assert next_follow_up_date("follow_up_2", sent) == "2026-12-11"
    assert next_follow_up_date("final", sent) is None


def test_outreach_thread_advances_through_the_cadence(tmp_path):
    tracker = JobTracker(tmp_path / "tracker.db")
    tracker.add_manual_job(
        "Acme", "React Developer", "https://example.com/job", location="Noida"
    )
    contact = tracker.add_outreach(
        "https://example.com/job",
        contact_name="Jane Doe",
        contact_role="Engineering Manager",
        channel="linkedin_message",
        next_follow_up="2026-12-04",
    )

    assert contact["stage"] == "initial"
    assert contact["status"] == "active"
    assert len(tracker.due_outreach(days=0, on_date="2026-12-04")) == 1

    first = tracker.record_outreach_sent(
        contact["outreach_id"], message="Initial note", sent_at="2026-12-04"
    )
    assert first["next_stage"] == "follow_up_1"
    assert first["next_follow_up"] == "2026-12-07"

    second = tracker.record_outreach_sent(
        contact["outreach_id"], message="Nudge", sent_at="2026-12-07"
    )
    assert second["next_stage"] == "follow_up_2"
    assert second["next_follow_up"] == "2026-12-11"

    third = tracker.record_outreach_sent(
        contact["outreach_id"], message="Portfolio", sent_at="2026-12-11"
    )
    assert third["next_stage"] == "final"
    assert third["next_follow_up"] == "2026-12-18"

    fourth = tracker.record_outreach_sent(
        contact["outreach_id"], message="Closing the loop", sent_at="2026-12-18"
    )
    assert fourth["status"] == "closed"
    assert fourth["next_stage"] is None
    assert tracker.due_outreach(days=30, on_date="2026-12-31") == []

    history = tracker.outreach_history(contact["outreach_id"])
    assert [event["stage"] for event in history] == [
        "initial", "follow_up_1", "follow_up_2", "final",
    ]
    assert len(tracker.list_outreach("closed")) == 1


def test_outreach_requires_a_tracked_job(tmp_path):
    tracker = JobTracker(tmp_path / "tracker.db")

    with pytest.raises(ValueError, match="Add the job"):
        tracker.add_outreach("https://example.com/missing")


def test_outreach_can_be_closed_or_paused(tmp_path):
    tracker = JobTracker(tmp_path / "tracker.db")
    tracker.add_manual_job("Acme", "React Developer", "https://example.com/job")
    contact = tracker.add_outreach(
        "https://example.com/job", next_follow_up="2026-12-04"
    )

    assert tracker.close_outreach(contact["outreach_id"], "replied") is True
    assert tracker.get_outreach(contact["outreach_id"])["status"] == "replied"
    assert tracker.close_outreach("missing-id") is False

    with pytest.raises(ValueError, match="Status must be"):
        tracker.close_outreach(contact["outreach_id"], "maybe")
