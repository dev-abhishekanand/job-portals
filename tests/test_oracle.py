import json
from urllib.parse import parse_qs, urlsplit

import pytest

from discovery import oracle


class FakeResponse:
    def __init__(self, payload):
        self.payload = json.dumps(payload).encode()

    def __enter__(self): return self
    def __exit__(self, *args): return False
    def read(self): return self.payload


def test_fetches_oracle_requisitions_and_detail(monkeypatch):
    calls = []

    def fake_urlopen(request, timeout):
        calls.append(request.full_url)
        parts = urlsplit(request.full_url)
        query = parse_qs(parts.query)
        if parts.path.endswith("recruitingCEJobRequisitions"):
            finder = query["finder"][0]
            assert "siteNumber=CX_45001" in finder
            assert 'location="India"' in finder
            assert query["expand"] == ["requisitionList.secondaryLocations"]
            return FakeResponse({"items": [{
                "TotalJobsCount": 1,
                "requisitionList": [{
                    "Id": "REQ-1", "Title": "Frontend Engineer",
                    "PrimaryLocation": "Bengaluru", "PrimaryLocationCountry": "India",
                    "PostedDate": "2026-11-29", "ShortDescriptionStr": "React role",
                }],
            }]})
        assert parts.path.endswith("recruitingCEJobRequisitionDetails")
        assert 'ById;Id="REQ-1",siteNumber=CX_45001' in query["finder"][0]
        return FakeResponse({"items": [{
            "ExternalDescriptionStr": "<p>React and TypeScript</p>",
            "ExternalQualificationsStr": "3+ years experience",
            "WorkplaceType": "ORA_HYBRID",
        }]})

    monkeypatch.setattr(oracle.urllib.request, "urlopen", fake_urlopen)
    monkeypatch.setattr(oracle.time, "sleep", lambda seconds: None)
    jobs = oracle.fetch_jobs("eeho.fa.us2.oraclecloud.com|CX_45001")
    assert len(jobs) == 1
    assert jobs[0]["source_id"] == "REQ-1"
    assert jobs[0]["company"] == "Oracle"
    assert "React" in jobs[0]["description"]
    assert "India" in jobs[0]["location"]
    assert jobs[0]["source"] == "OracleRecruitingCloud"
    assert len(calls) == 2


def test_rejects_wrong_oracle_host_or_site():
    with pytest.raises(ValueError):
        oracle.fetch_jobs("jobs.example.com|CX_1")
    with pytest.raises(ValueError):
        oracle.fetch_jobs("eeho.fa.us2.oraclecloud.com|wrong")
