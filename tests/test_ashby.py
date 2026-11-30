import json
from io import BytesIO
from unittest.mock import patch

import pytest

from discovery.ashby import fetch_jobs


def response(payload):
    return BytesIO(json.dumps(payload).encode("utf-8"))


def test_fetch_jobs_normalizes_ashby_posting():
    payload = {
        "jobs": [{
            "id": "ashby-123",
            "title": "Frontend Engineer",
            "location": "India",
            "workplaceType": "Remote",
            "employmentType": "FullTime",
            "descriptionPlain": "Build React and TypeScript applications. 3+ years experience.",
            "jobUrl": "https://jobs.ashbyhq.com/example/ashby-123",
            "publishedAt": "2026-11-29T10:00:00Z"
        }]
    }

    def fake_urlopen(request, timeout):
        assert request.full_url.endswith("/example")
        assert timeout == 20
        return response(payload)

    with patch("urllib.request.urlopen", fake_urlopen):
        jobs = fetch_jobs("example", "Example Company")

    assert len(jobs) == 1
    job = jobs[0]
    assert job["source_id"] == "ashby-123"
    assert job["company"] == "Example Company"
    assert job["title"] == "Frontend Engineer"
    assert job["location"] == "India"
    assert job["workplace_type"] == "Remote"
    assert job["employment_type"] == "FullTime"
    assert job["source"] == "Ashby"
    assert job["min_experience"] == 3


def test_ashby_secondary_locations_are_included():
    payload = {
        "jobs": [{
            "id": "multi-1",
            "title": "React Developer",
            "location": "Bengaluru, India",
            "secondaryLocations": [{"location": "Pune, India"}],
            "isRemote": False,
            "descriptionPlain": "React and JavaScript",
            "jobUrl": "https://jobs.ashbyhq.com/example/multi-1"
        }]
    }

    with patch("urllib.request.urlopen", return_value=response(payload)):
        job = fetch_jobs("example")[0]

    assert job["location"] == "Bengaluru, India, Pune, India"


def test_ashby_remote_boolean_is_normalized():
    payload = {
        "jobs": [{
            "id": "remote-1",
            "title": "Frontend Engineer",
            "location": "India",
            "isRemote": True,
            "descriptionPlain": "React and TypeScript"
        }]
    }

    with patch("urllib.request.urlopen", return_value=response(payload)):
        job = fetch_jobs("example")[0]

    assert job["workplace_type"] == "Remote"


def test_hybrid_is_not_misclassified_as_remote_when_is_remote_is_true():
    payload = {
        "jobs": [{
            "id": "hybrid-1",
            "title": "Frontend Engineer",
            "location": "Pune, India",
            "isRemote": True,
            "workplaceType": "Hybrid",
            "descriptionPlain": "React and TypeScript"
        }]
    }

    with patch("urllib.request.urlopen", return_value=response(payload)):
        job = fetch_jobs("example")[0]

    assert job["workplace_type"] == "Hybrid"


def test_unlisted_postings_are_skipped():
    payload = {
        "jobs": [{
            "id": "unlisted-1",
            "title": "Private listing",
            "isListed": False,
            "descriptionPlain": "React"
        }, {
            "id": "listed-1",
            "title": "Public listing",
            "isListed": True,
            "descriptionPlain": "React"
        }]
    }

    with patch("urllib.request.urlopen", return_value=response(payload)):
        jobs = fetch_jobs("example")

    assert [job["title"] for job in jobs] == ["Public listing"]


def test_invalid_ashby_board_name_is_rejected():
    with pytest.raises(ValueError, match="Invalid Ashby"):
        fetch_jobs("../invalid")


def test_non_list_ashby_jobs_are_rejected():
    with patch(
        "urllib.request.urlopen",
        return_value=response({"jobs": {}})
    ):
        with pytest.raises(ValueError, match="jobs.*list"):
            fetch_jobs("example")
