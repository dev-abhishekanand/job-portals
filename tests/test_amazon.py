import json
from urllib.parse import parse_qs, urlsplit

from discovery import amazon


class FakeResponse:
    def __init__(self, payload):
        self.payload = json.dumps(payload).encode("utf-8")

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def read(self):
        return self.payload


def test_fetches_and_normalizes_amazon_jobs(monkeypatch):
    payload = {
        "hits": 1,
        "jobs": [{
            "id_icims": "123456",
            "title": "Frontend Engineer",
            "description": "<p>Build frontend products.</p>",
            "basic_qualifications": "3+ years React experience",
            "preferred_qualifications": "TypeScript",
            "normalized_location": "Bengaluru, Karnataka, IND",
            "job_path": "/en/jobs/123456/frontend-engineer",
            "posted_date": "November 20, 2026",
        }],
    }
    requested = []

    def fake_urlopen(request, timeout):
        requested.append(request.full_url)
        query = parse_qs(urlsplit(request.full_url).query)
        assert query["normalized_country_code[]"] == ["IND"]
        assert query["result_limit"] == ["100"]
        assert timeout == 20
        return FakeResponse(payload)

    monkeypatch.setattr(amazon.urllib.request, "urlopen", fake_urlopen)
    jobs = amazon.fetch_jobs(company_name="Amazon")

    assert len(jobs) == 1
    assert jobs[0]["source_id"] == "123456"
    assert jobs[0]["company"] == "Amazon"
    assert jobs[0]["source"] == "Amazon"
    assert jobs[0]["published_at"] == "2026-11-20"
    assert "React" in jobs[0]["description"]
    assert jobs[0]["job_url"] == "https://www.amazon.jobs/en/jobs/123456/frontend-engineer"
    assert len(requested) == 1


def test_paginates_when_full_page_returned(monkeypatch):
    calls = []

    def fake_urlopen(request, timeout):
        calls.append(request.full_url)
        offset = int(parse_qs(urlsplit(request.full_url).query)["offset"][0])
        if offset == 0:
            rows = [{
                "id_icims": "1", "title": "Software Engineer",
                "job_path": "/en/jobs/1", "description": "React",
            }] * 100
        else:
            rows = [{
                "id_icims": "2", "title": "Frontend Engineer",
                "job_path": "/en/jobs/2", "description": "TypeScript",
            }]
        return FakeResponse({"hits": 101, "jobs": rows})

    monkeypatch.setattr(amazon.urllib.request, "urlopen", fake_urlopen)
    monkeypatch.setattr(amazon.time, "sleep", lambda seconds: None)
    jobs = amazon.fetch_jobs(max_pages=3)

    assert len(calls) == 2
    assert len(jobs) == 2


def test_rejects_external_job_paths():
    assert amazon._safe_job_url("//evil.example/job") == ""
    assert amazon._safe_job_url("https://evil.example/job") == ""


def test_requires_positive_page_limit():
    import pytest
    with pytest.raises(ValueError):
        amazon.fetch_jobs(max_pages=0)
