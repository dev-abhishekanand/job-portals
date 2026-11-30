import json
from urllib.parse import urlsplit

import pytest

from discovery import teamtailor


class FakeResponse:
    def __init__(self, payload):
        self.payload = json.dumps(payload).encode()

    def __enter__(self): return self
    def __exit__(self, *args): return False
    def read(self): return self.payload


def test_reads_teamtailor_json_feed_and_follows_next_page(monkeypatch):
    calls = []

    def fake_urlopen(request, timeout):
        calls.append(request.full_url)
        if len(calls) == 1:
            return FakeResponse({
                "title": "Polestar",
                "items": [{
                    "url": "https://polestar.teamtailor.com/jobs/100",
                    "_jobposting": {
                        "identifier": "100",
                        "title": "Frontend Engineer",
                        "description": "React and TypeScript",
                        "datePosted": "2026-11-29",
                        "employmentType": "FULL_TIME",
                        "jobLocation": [{
                            "address": {
                                "addressLocality": "Bengaluru",
                                "addressCountry": "India",
                            }
                        }],
                    },
                }],
                "next_url": "https://polestar.teamtailor.com/jobs.json?page=2&per_page=100",
            })
        return FakeResponse({"items": [{
            "url": "https://polestar.teamtailor.com/jobs/101",
            "_jobposting": {"identifier": "101", "title": "React Developer"},
        }]})

    monkeypatch.setattr(teamtailor.urllib.request, "urlopen", fake_urlopen)
    monkeypatch.setattr(teamtailor.time, "sleep", lambda seconds: None)
    jobs = teamtailor.fetch_jobs("polestar")
    assert len(jobs) == 2
    assert jobs[0]["company"] == "Polestar"
    assert jobs[0]["source_id"] == "100"
    assert jobs[0]["location"] == "Bengaluru, India"
    assert jobs[0]["source"] == "Teamtailor"
    assert len(calls) == 2


def test_rejects_next_url_on_another_host(monkeypatch):
    monkeypatch.setattr(
        teamtailor, "_get_json",
        lambda url, timeout: {"items": [], "next_url": "https://evil.example/jobs.json"},
    )
    with pytest.raises(ValueError, match="escaped"):
        teamtailor.fetch_jobs("polestar")


def test_rejects_invalid_board_slug():
    with pytest.raises(ValueError):
        teamtailor.fetch_jobs("https://polestar.teamtailor.com")
