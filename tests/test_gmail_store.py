from gmail_integration.store import GmailStore

def sample_message(message_id="m-1"):
    return {"message_id": message_id, "thread_id": "t-1", "received_at": "2026-12-01T09:00:00+00:00",
            "sender": "Recruiter <hr@example.com>", "subject": "Interview invitation",
            "snippet": "Please schedule an interview", "gmail_url": "https://mail.google.com/mail/u/0/#all/m-1",
            "category": "interview_invitation", "proposed_status": "interview", "confidence": "high",
            "reason": "Matched phrase", "matched_job_url": "https://jobs.example/1",
            "matched_company": "Acme", "matched_title": "React Developer"}

def test_message_is_saved_and_pending_until_reviewed(tmp_path):
    store = GmailStore(tmp_path / "tracker.db")
    store.save_message(sample_message())
    pending = store.list_messages("pending")
    assert len(pending) == 1
    assert pending[0]["proposed_status"] == "interview"
    assert store.counts()["pending"] == 1
    assert store.set_review_status("m-1", "approved") is True
    assert store.set_review_status("m-1", "ignored") is False
    assert store.counts()["approved"] == 1

def test_upsert_does_not_reset_a_reviewed_message(tmp_path):
    store = GmailStore(tmp_path / "tracker.db")
    store.save_message(sample_message())
    store.set_review_status("m-1", "ignored")
    store.save_message(sample_message())
    assert store.list_messages("ignored")[0]["message_id"] == "m-1"
    assert store.list_messages("pending") == []

def test_sync_state_round_trips(tmp_path):
    store = GmailStore(tmp_path / "tracker.db")
    assert store.get_state("cursor", "none") == "none"
    store.set_state("cursor", "123")
    assert store.get_state("cursor") == "123"
