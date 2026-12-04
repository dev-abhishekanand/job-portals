import json

import pytest

from discovery import phenom


class FakeResponse:
    def __init__(self, payload):
        self.payload = json.dumps(payload).encode()

    def __enter__(self): return self
    def __exit__(self, *args): return False
    def read(self): return self.payload


def test_fetches_phenom_list_and_detail(monkeypatch):
    calls = []

    def fake_urlopen(request, timeout):
        calls.append(json.loads(request.data))
        if calls[-1]["ddoKey"] == "refineSearch":
            return FakeResponse({"refineSearch": {
                "status": 200, "totalHits": 1,
                "data": {"jobs": [{
                    "jobSeqNo": "TESTREF123EXTERNALENIN",
                    "title": "Frontend Engineer",
                    "multi_location": [{"cityStateCountry": "Bengaluru, India"}],
                }]},
            }})
        return FakeResponse({"jobDetail": {
            "status": 200, "hits": 1,
            "data": {"job": {
                "title": "Frontend Engineer",
                "description": "<p>React and TypeScript</p>",
                "companyName": "Example Corp",
                "type": "Full time",
                "locationType": "Hybrid",
                "applyUrl": "https://jobs.example.com/apply/123",
                "postedDate": "2026-11-29T10:00:00+0000",
            }},
        }})

    monkeypatch.setattr(phenom.urllib.request, "urlopen", fake_urlopen)
    monkeypatch.setattr(phenom.time, "sleep", lambda seconds: None)
    jobs = phenom.fetch_jobs(
        "careers.example.com|TESTREF|in|en", max_jobs=5
    )
    assert len(jobs) == 1
    assert jobs[0]["source_id"] == "TESTREF123EXTERNALENIN"
    assert jobs[0]["company"] == "Example Corp"
    assert jobs[0]["location"] == "Bengaluru, India"
    assert jobs[0]["workplace_type"] == "Hybrid"
    assert jobs[0]["job_url"] == "https://jobs.example.com/apply/123"
    assert len(calls) == 2
    assert calls[0]["ddoKey"] == "refineSearch"
    assert calls[1]["ddoKey"] == "jobDetail"


def test_rejects_wrong_phenom_board_slug():
    with pytest.raises(ValueError):
        phenom.fetch_jobs("https://careers.example.com")


def test_detects_invalid_refnum_in_job_sequence(monkeypatch):
    monkeypatch.setattr(phenom, "_post_widget", lambda host, payload, timeout: {
        "refineSearch": {"status": 200, "totalHits": 1,
                         "data": {"jobs": [{"jobSeqNo": "OTHER123", "title": "Engineer"}]}}
    })
    with pytest.raises(ValueError, match="refNum"):
        phenom.fetch_jobs("careers.example.com|TESTREF|in|en", include_details=False)
