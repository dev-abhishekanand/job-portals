
from discovery.parser import parse_experience, normalize_job


def test_experience_range():
    result = parse_experience("Looking for developers with 3-5 years experience")

    assert result["min_experience"] == 3
    assert result["max_experience"] == 5


def test_plus_experience():
    result = parse_experience("4+ years of professional experience")

    assert result["min_experience"] == 4
    assert result["max_experience"] is None


def test_minimum_experience():
    result = parse_experience("Minimum of 3 years experience required")

    assert result["min_experience"] == 3
    assert result["max_experience"] is None


def test_maximum_experience():
    result = parse_experience("Experience up to 5 years")

    assert result["min_experience"] is None
    assert result["max_experience"] == 5


def test_plain_experience():
    result = parse_experience("3 years of experience in React development")

    assert result["min_experience"] == 3
    assert result["max_experience"] is None


def test_unknown_experience():
    result = parse_experience("Strong React and JavaScript skills required")

    assert result["min_experience"] is None
    assert result["max_experience"] is None


def test_normalize_job():
    raw_job = {
        "id": "12345",
        "company": "Example Technologies",
        "job_title": "React Developer",
        "job_description": "Looking for React developers with 3-5 years experience. Remote opportunity.",
        "location_name": "Remote - India",
        "url": "https://example.com/jobs/12345",
        "source": "Example ATS"
    }

    job = normalize_job(raw_job)

    assert job["source_id"] == "12345"
    assert job["title"] == "React Developer"
    assert job["min_experience"] == 3
    assert job["max_experience"] == 5
    assert job["workplace_type"] == "Remote"
    assert job["job_url"] == "https://example.com/jobs/12345"
def test_normalize_job_decodes_html_description():
    raw_job = {
        "title": "Frontend Engineer",
        "description": (
            "&lt;p&gt;Build interfaces using React and TypeScript.&lt;/p&gt;"
        )
    }

    job = normalize_job(raw_job)

    assert "<p>" not in job["description"]
    assert "React" in job["description"]
    assert "TypeScript" in job["description"]


def test_normalize_job_removes_html_tags():
    raw_job = {
        "title": "React Developer",
        "description": "<h2>Requirements</h2><p>3 years of React experience</p>"
    }

    job = normalize_job(raw_job)

    assert "<h2>" not in job["description"]
    assert "<p>" not in job["description"]
    assert "Requirements" in job["description"]
    assert "React" in job["description"]

def test_description_mentioning_remote_does_not_set_workplace_type():
    raw_job = {
        "title": "React Developer",
        "description": "Remote collaboration experience is preferred.",
        "location": "Bengaluru, India"
    }

    job = normalize_job(raw_job)

    assert job["workplace_type"] == ""