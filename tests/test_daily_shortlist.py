from matching.shortlist import build_daily_shortlist


def make_job(title, *, status="strong", application="not_applied", score=85,
             location="Noida, India", published="2026-11-30", skills=None, url="https://example.com/job"):
    import json
    return {
        "title": title, "company": "Acme", "match_status": status,
        "application_status": application, "score": score,
        "location": location, "published_at": published,
        "first_seen_at": "2026-11-30T00:00:00+00:00",
        "matched_skills": json.dumps(skills if skills is not None else ["React", "TypeScript"]),
        "job_url": url, "min_experience": 3, "max_experience": 5,
    }


def test_shortlist_ranks_relevant_fresh_jobs_first():
    jobs = [
        make_job("Python Backend Engineer", score=95, url="https://example.com/backend"),
        make_job("React Developer", score=82, url="https://example.com/react"),
    ]
    result = build_daily_shortlist(
        jobs,
        {"target_roles": ["React Developer"], "skills": ["React", "TypeScript"],
         "preferred_locations": ["Noida"]},
        today=__import__("datetime").date(2026, 11, 30),
    )
    assert result[0]["job"]["title"] == "React Developer"
    assert result[0]["priority_score"] > 0
    assert any("target role" in reason for reason in result[0]["reasons"])


def test_shortlist_excludes_rejected_and_already_applied_jobs():
    jobs = [
        make_job("React Developer", status="rejected", url="https://example.com/rejected"),
        make_job("React Developer", application="applied", url="https://example.com/applied"),
        make_job("Frontend Engineer", url="https://example.com/open"),
    ]
    result = build_daily_shortlist(jobs, {}, today=__import__("datetime").date(2026, 11, 30))
    assert len(result) == 1
    assert result[0]["job"]["job_url"] == "https://example.com/open"


def test_shortlist_excludes_jobs_without_a_source_publication_date():
    job = make_job("Next.js Developer", published="")
    result = build_daily_shortlist([job], {}, today=__import__("datetime").date(2026, 11, 30))
    assert result == []


def test_shortlist_includes_exactly_seven_day_old_postings():
    job = make_job("Next.js Developer", published="2026-11-23")
    result = build_daily_shortlist([job], {}, today=__import__("datetime").date(2026, 11, 30))
    assert len(result) == 1
    assert "Posted 7 day(s) ago" in result[0]["reasons"]


def test_shortlist_limit_and_unknown_dates_are_safe():
    jobs = [make_job("React Developer", published="2026-11-30", url=f"https://example.com/{i}") for i in range(4)]
    result = build_daily_shortlist(jobs, {}, limit=2, today=__import__("datetime").date(2026, 11, 30))
    assert len(result) == 2
    assert result[0]["priority_score"] == result[1]["priority_score"]



def test_shortlist_ignores_unrelated_manual_entries_without_skill_evidence():
    job = make_job("Office Administrator", status="potential", skills=[])
    result = build_daily_shortlist([job], {}, today=__import__("datetime").date(2026, 11, 30))
    assert result == []



def test_shortlist_excludes_eight_day_old_and_future_postings():
    jobs = [
        make_job("React Developer", published="2026-11-22", url="https://example.com/old"),
        make_job("React Developer", published="2026-12-01", url="https://example.com/future"),
    ]
    result = build_daily_shortlist(jobs, {}, today=__import__("datetime").date(2026, 11, 30))
    assert result == []
