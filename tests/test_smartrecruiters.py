import json
from io import BytesIO
from unittest.mock import patch

import pytest

from discovery import smartrecruiters


def response(payload):
    return BytesIO(json.dumps(payload).encode("utf-8"))


def test_fetch_jobs_paginates_and_normalizes_details():
    listing = {
        "totalFound": 1,
        "content": [{
            "id": "job-123",
            "name": "Frontend Engineer",
            "location": {"city": "Bengaluru", "region": "Karnataka", "country": "India"},
            "releasedDate": "2026-11-29T10:00:00Z"
        }]
    }
    details = {
        "id": "job-123",
        "name": "Frontend Engineer",
        "active": True,
        "location": {"city": "Bengaluru", "region": "Karnataka", "country": "India", "remote": False},
        "typeOfEmployment": {"label": "Full-time"},
        "applyUrl": "https://jobs.smartrecruiters.com/Example/123",
        "jobAd": {"sections": {
            "jobDescription": {"text": "Build React and TypeScript applications. 3+ years experience."},
            "qualifications": {"text": "Experience with Next.js and JavaScript."}
        }}
    }

    def fake_request(url, timeout):
        if url.endswith("/postings?limit=100&offset=0"):
            return listing
        if url.endswith("/postings/job-123"):
            return details
        raise AssertionError(url)

    with patch.object(smartrecruiters, "_request_json", side_effect=fake_request):
        jobs = smartrecruiters.fetch_jobs("Example", "Example Company", detail_pause=0)

    assert len(jobs) == 1
    job = jobs[0]
    assert job["source_id"] == "job-123"
    assert job["company"] == "Example Company"
    assert job["title"] == "Frontend Engineer"
    assert job["location"] == "Bengaluru, Karnataka, India"
    assert job["employment_type"] == "Full-time"
    assert job["job_url"] == "https://jobs.smartrecruiters.com/Example/123"
    assert job["min_experience"] == 3
    assert "Next.js" in job["description"]


def test_inactive_postings_are_skipped():
    listing = {"totalFound": 1, "content": [{"id": "closed", "name": "Closed role"}]}
    details = {"id": "closed", "active": False}
    with patch.object(smartrecruiters, "_request_json", side_effect=[listing, details]):
        assert smartrecruiters.fetch_jobs("Example", detail_pause=0) == []


def test_invalid_company_identifier_is_rejected():
    with pytest.raises(ValueError, match="Invalid SmartRecruiters"):
        smartrecruiters.fetch_jobs("../bad")


def test_unexpected_listing_shape_is_rejected():
    with patch.object(smartrecruiters, "_request_json", return_value={"content": {}}):
        with pytest.raises(ValueError, match="content must be a list"):
            smartrecruiters.fetch_jobs("Example")
