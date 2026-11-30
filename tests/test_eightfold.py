import json
from urllib.parse import parse_qs, urlsplit

import pytest

from discovery import eightfold


def test_fetches_microsoft_eightfold_list_and_details(monkeypatch):
    calls = []

    def fake_get_json(url, timeout):
        calls.append(url)
        parts = urlsplit(url)
        query = parse_qs(parts.query)
        if parts.path.endswith("/search"):
            assert query["domain"] == ["microsoft.com"]
            assert query["location"] == ["India"]
            return {"data": {"count": 1, "positions": [{
                "id": 123,
                "name": "Frontend Software Engineer",
                "positionUrl": "/careers/job/123",
                "locations": ["Noida, India"],
                "workLocationOption": "hybrid",
                "postedTs": 1795132800,
            }]}}
        assert parts.path.endswith("/position_details")
        assert query["position_id"] == ["123"]
        return {"data": {"jobDescription": "<p>React and TypeScript experience.</p>"}}

    monkeypatch.setattr(eightfold, "_get_json", fake_get_json)
    monkeypatch.setattr(eightfold.time, "sleep", lambda seconds: None)
    jobs = eightfold.fetch_jobs("apply.careers.microsoft.com|microsoft.com")

    assert len(jobs) == 1
    assert jobs[0]["title"] == "Frontend Software Engineer"
    assert jobs[0]["workplace_type"] == "Hybrid"
    assert "React" in jobs[0]["description"]
    assert jobs[0]["job_url"] == "https://apply.careers.microsoft.com/careers/job/123"
    assert len(calls) == 2


def test_rejects_invalid_eightfold_registry_value():
    with pytest.raises(ValueError):
        eightfold.fetch_jobs("https://not-a-board")


def test_unexpected_search_response_is_not_silently_empty(monkeypatch):
    monkeypatch.setattr(eightfold, "_get_json", lambda url, timeout: {"message": "PCSX disabled"})
    with pytest.raises(ValueError, match="PCSX disabled"):
        eightfold.fetch_jobs("apply.careers.microsoft.com|microsoft.com")
