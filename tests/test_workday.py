import json
from io import BytesIO
from unittest.mock import patch

import pytest

from discovery import workday


def response(payload):
    return BytesIO(json.dumps(payload).encode("utf-8"))


def test_workday_site_url_parses_tenant_and_site():
    tenant, site, base, public = workday._site_config(
        "https://nvidia.wd5.myworkdayjobs.com/en-US/NVIDIAExternalCareerSite"
    )
    assert tenant == "nvidia"
    assert site == "NVIDIAExternalCareerSite"
    assert base == "https://nvidia.wd5.myworkdayjobs.com/wday/cxs/nvidia/NVIDIAExternalCareerSite"
    assert public == "https://nvidia.wd5.myworkdayjobs.com/en-US/NVIDIAExternalCareerSite"


def test_fetch_jobs_normalizes_listing_and_detail():
    listing = {
        "total": 1,
        "jobPostings": [{
            "title": "Frontend Software Engineer",
            "externalPath": "/job/India-Bengaluru/Frontend-Software-Engineer_JR123"
        }]
    }
    detail = {"jobPostingInfo": {
        "title": "Frontend Software Engineer",
        "jobReqId": "JR123",
        "jobDescription": "Build React and TypeScript web applications. 3+ years experience.",
        "location": {"descriptor": "India, Bengaluru"},
        "additionalLocations": [{"descriptor": "India, Pune"}],
        "timeType": "Full time",
        "startDate": "2026-11-29",
        "externalUrl": "https://nvidia.wd5.myworkdayjobs.com/NVIDIAExternalCareerSite/job/India-Bengaluru/Frontend-Software-Engineer_JR123"
    }}

    def fake_request(url, method="GET", body=None, timeout=25):
        if url.endswith("/jobs"):
            assert method == "POST"
            assert body["limit"] == 20
            return listing
        assert url.endswith("/NVIDIAExternalCareerSite/job/India-Bengaluru/Frontend-Software-Engineer_JR123")
        return detail

    with patch.object(workday, "_request_json", side_effect=fake_request):
        jobs = workday.fetch_jobs(
            "https://nvidia.wd5.myworkdayjobs.com/NVIDIAExternalCareerSite",
            "NVIDIA"
        )
    assert len(jobs) == 1
    job = jobs[0]
    assert job["source_id"] == "JR123"
    assert job["company"] == "NVIDIA"
    assert job["title"] == "Frontend Software Engineer"
    assert "Pune" in job["location"]
    assert job["employment_type"] == "Full time"
    assert job["min_experience"] == 3
    assert job["source"] == "Workday"
    assert job["published_at"] == ""  # startDate is not a posting date


def test_invalid_workday_site_url_is_rejected():
    with pytest.raises(ValueError, match="Workday"):
        workday.fetch_jobs("https://example.com/careers")


def test_unexpected_workday_payload_is_rejected():
    with patch.object(workday, "_request_json", return_value={"jobPostings": {}}):
        with pytest.raises(ValueError, match="jobPostings must be a list"):
            workday.fetch_jobs("https://nvidia.wd5.myworkdayjobs.com/NVIDIAExternalCareerSite")
