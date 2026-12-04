import json
from urllib.parse import parse_qs, urlsplit

import pytest

from discovery import jibe


class FakeResponse:
    def __init__(self, payload):
        self.payload = json.dumps(payload).encode()

    def __enter__(self): return self
    def __exit__(self, *args): return False
    def read(self): return self.payload


def test_reads_jibe_job_data_and_paginates(monkeypatch):
    calls = []

    def fake_urlopen(request, timeout):
        calls.append(request.full_url)
        query = parse_qs(urlsplit(request.full_url).query)
        page = int(query["page"][0])
        if page == 1:
            return FakeResponse({
                "totalCount": 101,
                "jobs": [{
                    "data": {
                        "id": "J-1", "title": "Frontend Engineer",
                        "description": "React and TypeScript",
                        "street_address": "Bengaluru, India",
                        "posted_date": "2026-11-28",
                        "url": "/job/frontend-engineer/J-1",
                        "employment_type": "Full time",
                    }
                }] * 100,
            })
        return FakeResponse({
            "totalCount": 101,
            "jobs": [{"data": {
                "id": "J-2", "title": "React Developer",
                "url": "/job/react-developer/J-2",
            }}],
        })

    monkeypatch.setattr(jibe.urllib.request, "urlopen", fake_urlopen)
    monkeypatch.setattr(jibe.time, "sleep", lambda seconds: None)
    jobs = jibe.fetch_jobs("careers.example.com", company_name="Example", crawl_delay=0)
    assert len(jobs) == 2
    assert jobs[0]["company"] == "Example"
    assert jobs[0]["source_id"] == "J-1"
    assert jobs[0]["location"] == "Bengaluru, India"
    assert jobs[0]["source"] == "Jibe"
    assert len(calls) == 2


def test_jibe_enforces_five_second_delay(monkeypatch):
    delays = []
    monkeypatch.setattr(jibe, "_get_json", lambda url, timeout: {
        "totalCount": 101, "jobs": [{"data": {
            "id": "1", "title": "Engineer", "url": "/job/1"
        }}] * 100,
    })
    monkeypatch.setattr(jibe.time, "sleep", delays.append)
    jibe.fetch_jobs("careers.example.com", max_pages=2, crawl_delay=0)
    assert delays == [5]


def test_rejects_invalid_jibe_host():
    with pytest.raises(ValueError):
        jibe.fetch_jobs("https://careers.example.com")
