import json

import pytest

from discovery import atlassian


class FakeResponse:
    def __init__(self, payload):
        self.payload = json.dumps(payload).encode("utf-8")

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def read(self):
        return self.payload


def test_fetches_atlassian_public_listings(monkeypatch):
    payload = [{
        "id": 987,
        "title": "Senior Frontend Software Engineer",
        "locations": ["Bengaluru - India", "Remote - India"],
        "portalJobPost": {
            "portalUrl": "https://www.atlassian.com/company/careers/details/987"
        },
        "applyUrl": "https://jobs.icims.com/atlassian/job/987?mode=apply",
    }]

    def fake_urlopen(request, timeout):
        assert request.full_url == atlassian.LISTINGS_URL
        assert timeout == 20
        return FakeResponse(payload)

    monkeypatch.setattr(atlassian.urllib.request, "urlopen", fake_urlopen)
    jobs = atlassian.fetch_jobs(
        "https://www.atlassian.com/company/careers/all-jobs"
    )

    assert len(jobs) == 1
    assert jobs[0]["source_id"] == "987"
    assert jobs[0]["title"] == "Senior Frontend Software Engineer"
    assert "Bengaluru" in jobs[0]["location"]
    assert jobs[0]["job_url"].startswith("https://www.atlassian.com/")
    assert jobs[0]["source"] == "Atlassian"


def test_uses_apply_url_when_posting_url_missing(monkeypatch):
    payload = [{
        "id": "A-1",
        "title": "Frontend Engineer",
        "locations": ["India"],
        "applyUrl": "https://jobs.example.com/apply/A-1",
    }]
    monkeypatch.setattr(
        atlassian.urllib.request, "urlopen",
        lambda request, timeout: FakeResponse(payload)
    )
    jobs = atlassian.fetch_jobs()
    assert jobs[0]["job_url"] == "https://jobs.example.com/apply/A-1"


def test_rejects_non_atlassian_career_url():
    with pytest.raises(ValueError):
        atlassian.fetch_jobs("https://evil.example/careers")


def test_rejects_unexpected_feed_shape(monkeypatch):
    monkeypatch.setattr(
        atlassian.urllib.request, "urlopen",
        lambda request, timeout: FakeResponse({"jobs": []})
    )
    with pytest.raises(ValueError, match="expected a JSON array"):
        atlassian.fetch_jobs()
