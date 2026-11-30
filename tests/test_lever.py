
import json
from io import BytesIO
from unittest.mock import patch

import pytest

from discovery.lever import fetch_jobs


def mock_response(payload):
    return BytesIO(json.dumps(payload).encode("utf-8"))


def test_fetch_jobs_normalizes_lever_response():
    payload = [
        {
            "id": "lever-job-123",
            "text": "React Developer",
            "categories": {
                "location": "Pune, India",
                "commitment": "Full-time",
                "allLocations": ["Pune, India"]
            },
            "descriptionPlain": (
                "We need a React developer with TypeScript, "
                "JavaScript, Redux and REST API experience."
            ),
            "hostedUrl": "https://jobs.lever.co/example/lever-job-123",
            "workplaceType": "hybrid",
            "createdAt": 1796000000000
        }
    ]

    with patch(
        "urllib.request.urlopen",
        return_value=mock_response(payload)
    ):
        jobs = fetch_jobs("example", "Example Company")

    assert len(jobs) == 1

    job = jobs[0]

    assert job["source_id"] == "lever-job-123"
    assert job["company"] == "Example Company"
    assert job["title"] == "React Developer"
    assert job["location"] == "Pune, India"
    assert job["workplace_type"] == "Hybrid"
    assert job["employment_type"] == "Full-time"
    assert job["source"] == "Lever"
    assert job["job_url"] == (
        "https://jobs.lever.co/example/lever-job-123"
    )
    assert "TypeScript" in job["description"]


def test_lever_workplace_types_are_normalized():
    payload = [
        {
            "id": "remote-1",
            "text": "Frontend Developer",
            "categories": {"location": "India"},
            "descriptionPlain": "React and TypeScript",
            "workplaceType": "remote",
            "hostedUrl": "https://jobs.lever.co/example/remote-1"
        },
        {
            "id": "onsite-1",
            "text": "Frontend Developer",
            "categories": {"location": "Pune, India"},
            "descriptionPlain": "React and TypeScript",
            "workplaceType": "on-site",
            "hostedUrl": "https://jobs.lever.co/example/onsite-1"
        }
    ]

    with patch(
        "urllib.request.urlopen",
        return_value=mock_response(payload)
    ):
        jobs = fetch_jobs("example", "Example Company")

    assert jobs[0]["workplace_type"] == "Remote"
    assert jobs[1]["workplace_type"] == "Onsite"


def test_invalid_lever_site_identifier_is_rejected():
    with pytest.raises(ValueError, match="Invalid Lever site identifier"):
        fetch_jobs("../invalid-site")


def test_empty_lever_site_returns_empty_list():
    with patch(
        "urllib.request.urlopen",
        return_value=mock_response([])
    ):
        jobs = fetch_jobs("example", "Example Company")

    assert jobs == []


def test_non_list_lever_response_is_rejected():
    with patch(
        "urllib.request.urlopen",
        return_value=mock_response({"error": "unexpected response"})
    ):
        with pytest.raises(ValueError, match="expected a list"):
            fetch_jobs("example", "Example Company")


def test_lever_nested_sections_are_included_and_experience_is_parsed():
    payload = [{
        "id": "lingaro-style-1",
        "text": "Front End Developer",
        "categories": {"location": "India"},
        "workplaceType": "remote",
        "descriptionPlain": "Build React and Next.js applications.",
        "additional": {"text": "Full-time remote role."},
        "lists": [{
            "text": "What we're looking for",
            "content": [
                {"text": "5+ years of professional experience"},
                {"content": "Strong JavaScript and TypeScript"}
            ]
        }],
        "hostedUrl": "https://jobs.lever.co/example/lingaro-style-1"
    }]

    with patch(
        "urllib.request.urlopen",
        return_value=mock_response(payload)
    ):
        job = fetch_jobs("example", "Example Company")[0]

    assert "5+ years of professional experience" in job["description"]
    assert "TypeScript" in job["description"]
    assert job["min_experience"] == 5
    assert job["max_experience"] is None
