
import json

import pytest

from discovery import greenhouse


class FakeResponse:
    def __init__(self, payload):
        self.payload = json.dumps(payload).encode("utf-8")

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        return False

    def read(self):
        return self.payload


def test_fetch_jobs_normalizes_greenhouse_response(monkeypatch):
    payload = {
        "jobs": [
            {
                "id": 12345,
                "title": "React Developer",
                "content": "Looking for React developers with 3-5 years experience.",
                "location": {
                    "name": "Bengaluru, India"
                },
                "absolute_url": "https://boards.greenhouse.io/example/jobs/12345",
                "updated_at": "2026-11-29T10:00:00Z"
            }
        ]
    }

    def fake_urlopen(request, timeout):
        assert "example-board" in request.full_url
        assert "content=true" in request.full_url
        assert timeout == 20
        return FakeResponse(payload)

    monkeypatch.setattr(greenhouse.urllib.request, "urlopen", fake_urlopen)

    jobs = greenhouse.fetch_jobs("example-board", "Example Technologies")

    assert len(jobs) == 1

    job = jobs[0]

    assert job["source_id"] == "12345"
    assert job["company"] == "Example Technologies"
    assert job["title"] == "React Developer"
    assert job["location"] == "Bengaluru, India"
    assert job["min_experience"] == 3
    assert job["max_experience"] == 5
    assert job["source"] == "Greenhouse"
    # updated_at is not the original posting date and must not pass freshness.
    assert job["published_at"] == ""


def test_invalid_board_token_is_rejected():
    with pytest.raises(ValueError):
        greenhouse.fetch_jobs("../invalid-token")


def test_empty_board_returns_empty_list(monkeypatch):
    payload = {"jobs": []}

    def fake_urlopen(request, timeout):
        return FakeResponse(payload)

    monkeypatch.setattr(greenhouse.urllib.request, "urlopen", fake_urlopen)

    jobs = greenhouse.fetch_jobs("example-board")

    assert jobs == []
