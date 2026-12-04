from datetime import date

from matching.freshness import filter_fresh_jobs, is_job_fresh


def test_freshness_window_includes_today_and_seven_days_ago():
    today = date(2026, 11, 30)
    assert is_job_fresh({"published_at": "2026-11-30"}, today=today)
    assert is_job_fresh({"published_at": "2026-11-23"}, today=today)


def test_freshness_window_excludes_eight_days_ago_and_future_dates():
    today = date(2026, 11, 30)
    assert not is_job_fresh({"published_at": "2026-11-22"}, today=today)
    assert not is_job_fresh({"published_at": "2026-12-01"}, today=today)


def test_missing_or_invalid_publication_date_is_not_treated_as_fresh():
    today = date(2026, 11, 30)
    assert not is_job_fresh({"published_at": ""}, today=today)
    assert not is_job_fresh({"published_at": None}, today=today)
    assert not is_job_fresh({"published_at": "not-a-date"}, today=today)


def test_filter_fresh_jobs_returns_only_verifiably_recent_postings():
    today = date(2026, 11, 30)
    jobs = [
        {"id": 1, "published_at": "2026-11-30"},
        {"id": 2, "published_at": "2026-11-23"},
        {"id": 3, "published_at": "2026-11-22"},
        {"id": 4, "published_at": ""},
    ]
    fresh, excluded = filter_fresh_jobs(jobs, today=today)
    assert [job["id"] for job in fresh] == [1, 2]
    assert excluded == 2
