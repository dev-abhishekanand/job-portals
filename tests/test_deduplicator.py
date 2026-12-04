
from discovery.deduplicator import (
    normalize_url,
    get_job_identity,
    deduplicate_jobs
)


def test_same_source_and_id_are_duplicates():
    jobs = [
        {"source": "Greenhouse", "source_id": "123", "title": "React Developer"},
        {"source": "Greenhouse", "source_id": "123", "title": "React Developer"}
    ]

    result = deduplicate_jobs(jobs)

    assert len(result) == 1


def test_same_id_from_different_sources_are_not_duplicates():
    jobs = [
        {"source": "Greenhouse", "source_id": "123"},
        {"source": "Lever", "source_id": "123"}
    ]

    result = deduplicate_jobs(jobs)

    assert len(result) == 2


def test_same_url_from_different_sources_are_duplicates():
    jobs = [
        {
            "source": "Greenhouse",
            "job_url": "https://example.com/jobs/123"
        },
        {
            "source": "Lever",
            "job_url": "https://example.com/jobs/123"
        }
    ]

    result = deduplicate_jobs(jobs)

    assert len(result) == 1


def test_url_trailing_slash_is_normalized():
    jobs = [
        {"job_url": "https://example.com/jobs/123/"},
        {"job_url": "https://example.com/jobs/123"}
    ]

    result = deduplicate_jobs(jobs)

    assert len(result) == 1


def test_jobs_without_identity_are_retained():
    jobs = [
        {"title": "React Developer", "company": "Example"},
        {"title": "React Developer", "company": "Example"}
    ]

    result = deduplicate_jobs(jobs)

    assert len(result) == 2


def test_normalize_url_removes_fragment():
    url = "https://example.com/jobs/123#details"

    result = normalize_url(url)

    assert result == "https://example.com/jobs/123"
