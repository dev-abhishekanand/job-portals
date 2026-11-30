import json
from io import BytesIO
from unittest.mock import patch

import pytest

from discovery.workable import fetch_jobs


def response(payload):
    return BytesIO(json.dumps(payload).encode("utf-8"))


def test_fetch_jobs_normalizes_workable_widget_response():
    payload = {
        "name": "Example Co",
        "jobs": [{
            "title": "React Developer",
            "shortcode": "AB12CD",
            "employment_type": "Full-time",
            "telecommuting": True,
            "city": "Bengaluru",
            "state": "Karnataka",
            "country": "India",
            "published_on": "2026-11-29",
            "url": "https://apply.workable.com/example/j/AB12CD",
            "application_url": "https://apply.workable.com/example/j/AB12CD/apply",
            "description": "Build React and TypeScript apps. 3+ years experience."
        }]
    }
    with patch("urllib.request.urlopen", return_value=response(payload)):
        jobs = fetch_jobs("example", "Example Company")
    assert len(jobs) == 1
    job = jobs[0]
    assert job["source_id"] == "AB12CD"
    assert job["company"] == "Example Company"
    assert job["title"] == "React Developer"
    assert job["location"] == "Bengaluru, Karnataka, India"
    assert job["workplace_type"] == "Remote"
    assert job["job_url"].endswith("/apply")
    assert job["min_experience"] == 3


def test_workable_secondary_locations_are_included():
    payload = {"jobs": [{
        "title": "Frontend Engineer",
        "shortcode": "XY9",
        "locations": [
            {"city": "Pune", "country": "India"},
            {"city": "Noida", "state": "UP", "country": "India"}
        ],
        "description": "React and Next.js"
    }]}
    with patch("urllib.request.urlopen", return_value=response(payload)):
        job = fetch_jobs("example")[0]
    assert "Pune, India" in job["location"]
    assert "Noida, UP, India" in job["location"]


def test_invalid_workable_slug_is_rejected():
    with pytest.raises(ValueError, match="Invalid Workable"):
        fetch_jobs("../invalid")


def test_unexpected_workable_response_is_rejected():
    with patch("urllib.request.urlopen", return_value=response({"jobs": {}})):
        with pytest.raises(ValueError, match="jobs.*list"):
            fetch_jobs("example")
