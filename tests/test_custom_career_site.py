import json

import pytest

from discovery import custom_career_site


class FakeResponse:
    def __init__(self, body):
        self.body = body.encode("utf-8")

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def read(self):
        return self.body


def test_extracts_jobposting_jsonld_and_normalizes_fields(monkeypatch):
    payload = {
        "@context": "https://schema.org",
        "@type": "JobPosting",
        "identifier": {"@type": "PropertyValue", "value": "FE-123"},
        "title": "Frontend Engineer",
        "description": "<p>Build React applications with TypeScript.</p>",
        "datePosted": "2026-11-20",
        "employmentType": "FULL_TIME",
        "jobLocation": {"address": {
            "addressLocality": "Bengaluru",
            "addressRegion": "Karnataka",
            "addressCountry": "IN"
        }},
        "url": "/careers/jobs/FE-123",
    }
    html = '<script type="application/ld+json">' + json.dumps(payload) + "</script>"

    def fake_fetch(url, timeout):
        if url.endswith("sitemap.xml"):
            raise RuntimeError("not found")
        return html

    monkeypatch.setattr(custom_career_site, "_fetch", fake_fetch)
    jobs = custom_career_site.fetch_jobs(
        "https://careers.example.com/jobs", "Example"
    )

    assert len(jobs) == 1
    job = jobs[0]
    assert job["source_id"] == "FE-123"
    assert job["title"] == "Frontend Engineer"
    assert "Bengaluru" in job["location"]
    assert job["job_url"] == "https://careers.example.com/careers/jobs/FE-123"
    assert job["source"] == "CustomCareerSite"


def test_reads_jobposting_inside_graph_and_lists(monkeypatch):
    posting = {
        "@type": "JobPosting",
        "title": "React Developer",
        "url": "https://careers.example.com/jobs/react",
        "description": "React and JavaScript",
    }
    payload = {"@graph": [{"@type": "Organization", "name": "Example"}, posting]}
    html = '<script type="application/ld+json">' + json.dumps(payload) + "</script>"

    monkeypatch.setattr(
        custom_career_site, "_fetch",
        lambda url, timeout: html if not url.endswith("sitemap.xml") else (_ for _ in ()).throw(RuntimeError("missing"))
    )
    jobs = custom_career_site.fetch_jobs("https://careers.example.com/careers")
    assert len(jobs) == 1
    assert jobs[0]["title"] == "React Developer"


def test_rejects_non_http_career_url():
    with pytest.raises(ValueError):
        custom_career_site.fetch_jobs("javascript:alert(1)")


def test_verify_requires_structured_jobs(monkeypatch):
    monkeypatch.setattr(custom_career_site, "fetch_jobs", lambda url: [])
    with pytest.raises(RuntimeError, match="no JobPosting JSON-LD"):
        custom_career_site.verify_company("https://careers.example.com")


def test_follows_same_site_job_links_from_career_page(monkeypatch):
    posting = {
        "@type": "JobPosting",
        "title": "React Engineer",
        "identifier": {"value": "R-9"},
        "url": "https://careers.example.com/jobs/R-9",
        "description": "React and TypeScript",
    }
    detail = '<script type="application/ld+json">' + json.dumps(posting) + "</script>"
    calls = []

    def fake_fetch(url, timeout):
        calls.append(url)
        if url.endswith("sitemap.xml"):
            raise RuntimeError("missing sitemap")
        if url == "https://careers.example.com/careers":
            return '<a href="/jobs/R-9">React Engineer</a>'
        if url == "https://careers.example.com/jobs/R-9":
            return detail
        raise AssertionError(f"Unexpected URL: {url}")

    monkeypatch.setattr(custom_career_site, "_fetch", fake_fetch)
    monkeypatch.setattr(custom_career_site.time, "sleep", lambda seconds: None)
    jobs = custom_career_site.fetch_jobs("https://careers.example.com/careers")

    assert len(jobs) == 1
    assert jobs[0]["title"] == "React Engineer"
    assert "https://careers.example.com/jobs/R-9" in calls
