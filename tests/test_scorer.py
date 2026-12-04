
import json
from pathlib import Path

from matching.scorer import calculate_job_score


PROFILE_PATH = Path("config/profile.json")


def load_profile():
    if PROFILE_PATH.exists():
        with PROFILE_PATH.open(encoding="utf-8") as file:
            return json.load(file)

    # Keep the test suite runnable in CI without committing personal data.
    return {
        "candidate": {
            "experience_years": 3.5,
            "minimum_job_experience": 2,
            "maximum_job_experience": 5,
            "notice_period_days": 0,
            "immediate_joiner": True
        },
        "target_roles": [
            "React Developer",
            "Frontend Developer",
            "Frontend Engineer",
            "Next.js Developer",
            "UI Developer"
        ],
        "skills": [
            "React", "Next.js", "JavaScript", "TypeScript", "HTML", "CSS",
            "Redux", "Context API", "TanStack Query", "REST API", "GraphQL",
            "WebSockets", "SSR", "SSG", "Tailwind CSS", "Material UI",
            "Bootstrap", "Git", "CI/CD"
        ],
        "preferred_locations": [
            "Remote", "Noida", "Pune", "Bengaluru", "Hyderabad",
            "Gurugram", "Gurgaon", "Mumbai", "Delhi"
        ],
        "workplace_preferences": ["Remote", "Hybrid", "Onsite"],
        "country": "India"
    }


def test_react_job_matches():
    profile = load_profile()

    job = {
        "title": "React Developer",
        "description": (
            "React, Next.js, TypeScript, JavaScript, Redux, "
            "REST API, HTML, CSS, Tailwind CSS"
        ),
        "location": "Remote India",
        "min_experience": 3,
        "max_experience": 5,
        "workplace_type": "Remote"
    }

    result = calculate_job_score(job, profile)

    assert result["matched"] is True
    assert result["score"] >= 45
    assert "React" in result["matched_skills"]
    assert result["rejection_reasons"] == []


def test_unrelated_job_is_rejected():
    profile = load_profile()

    job = {
        "title": "Sales Manager",
        "description": "Sales, marketing and business development",
        "location": "Mumbai",
        "min_experience": 2,
        "max_experience": 5,
        "workplace_type": "Onsite"
    }

    result = calculate_job_score(job, profile)

    assert result["matched"] is False
    assert "Unrelated job title" in result["rejection_reasons"]


def test_experience_mismatch():
    profile = load_profile()

    job = {
        "title": "React Developer",
        "description": "React, JavaScript, TypeScript",
        "location": "Noida",
        "min_experience": 8,
        "max_experience": 12,
        "workplace_type": "Onsite"
    }

    result = calculate_job_score(job, profile)

    assert result["breakdown"]["experience"] == 0
    assert result["matched"] is False
    assert any(
        "experience" in reason.lower()
        for reason in result["rejection_reasons"]
    )


def test_skill_aliases_are_recognized():
    profile = load_profile()

    job = {
        "title": "Senior React.js Engineer",
        "description": (
            "React.js, NextJS, TS, JS, Redux Toolkit and MUI"
        ),
        "location": "Remote India",
        "min_experience": 3,
        "max_experience": 5,
        "workplace_type": "Remote"
    }

    result = calculate_job_score(job, profile)

    assert result["matched"] is True
    assert "React" in result["matched_skills"]
    assert "Next.js" in result["matched_skills"]
    assert "TypeScript" in result["matched_skills"]
    assert "JavaScript" in result["matched_skills"]
    assert "Redux" in result["matched_skills"]
    assert "Material UI" in result["matched_skills"]


def test_react_native_mobile_job_is_rejected():
    profile = load_profile()

    job = {
        "title": "React Native Developer",
        "description": "React Native, JavaScript and mobile development",
        "location": "Remote India",
        "min_experience": 2,
        "max_experience": 5,
        "workplace_type": "Remote"
    }

    result = calculate_job_score(job, profile)

    assert result["matched"] is False
    assert any(
        "react native" in reason.lower()
        for reason in result["rejection_reasons"]
    )


def test_missing_experience_does_not_cause_automatic_rejection():
    profile = load_profile()

    job = {
        "title": "Frontend Developer",
        "description": (
            "React, JavaScript, TypeScript, HTML and CSS"
        ),
        "location": "Pune",
        "min_experience": None,
        "max_experience": None,
        "workplace_type": "Hybrid"
    }

    result = calculate_job_score(job, profile)

    assert result["breakdown"]["experience"] == 10
    assert result["matched"] is True
def test_strong_match_classification():
    profile = load_profile()

    job = {
        "title": "React Developer",
        "description": (
            "React, Next.js, TypeScript, JavaScript, "
            "Redux and REST API"
        ),
        "location": "Remote India",
        "min_experience": 3,
        "max_experience": 5,
        "workplace_type": "Remote"
    }

    result = calculate_job_score(job, profile)

    assert result["status"] == "strong"
    assert result["matched"] is True
    assert len(result["matched_skills"]) >= 2
    assert result["rejection_reasons"] == []


def test_potential_match_classification():
    profile = load_profile()

    job = {
        "title": "Frontend Developer",
        "description": "React development and frontend components",
        "location": "Pune",
        "min_experience": None,
        "max_experience": None,
        "workplace_type": "Hybrid"
    }

    result = calculate_job_score(job, profile)

    assert result["status"] == "potential"
    assert result["matched"] is True
    assert result["rejection_reasons"] == []


def test_unsuitable_location_is_rejected():
    profile = load_profile()

    job = {
        "title": "React Developer",
        "description": "React, TypeScript, JavaScript and Redux",
        "location": "Barcelona, Spain",
        "min_experience": 3,
        "max_experience": 5,
        "workplace_type": "Onsite"
    }

    result = calculate_job_score(job, profile)

    assert result["status"] == "rejected"
    assert result["matched"] is False
    assert result["rejection_reasons"]


def test_mobile_application_web_developer_is_rejected():
    profile = load_profile()
    job = {
        "title": "Senior Mobile - Application & Web Developer",
        "description": "React, JavaScript, TypeScript, HTML, CSS",
        "location": "India - Bengaluru",
        "min_experience": 5,
        "max_experience": 8,
        "workplace_type": ""
    }

    result = calculate_job_score(job, profile)

    assert result["status"] == "rejected"
    assert any(
        "mobile-focused" in reason.lower()
        for reason in result["rejection_reasons"]
    )


def test_mobile_responsive_frontend_job_is_not_excluded():
    profile = load_profile()
    job = {
        "title": "Frontend Developer",
        "description": (
            "React, TypeScript, JavaScript, responsive mobile web design"
        ),
        "location": "Pune",
        "min_experience": 3,
        "max_experience": 5,
        "workplace_type": "Hybrid"
    }

    result = calculate_job_score(job, profile)

    assert result["status"] != "rejected"
    assert not any(
        "mobile-focused" in reason.lower()
        for reason in result["rejection_reasons"]
    )


def test_five_to_eight_year_role_is_rejected_for_3_5_year_candidate():
    profile = load_profile()
    job = {
        "title": "React Developer",
        "description": "React, JavaScript, TypeScript, Redux",
        "location": "Pune",
        "min_experience": 5,
        "max_experience": 8,
        "workplace_type": "Hybrid"
    }

    result = calculate_job_score(job, profile)

    assert result["status"] == "rejected"
    assert result["breakdown"]["experience"] == 0


def test_four_year_requirement_is_potential_for_3_5_year_candidate():
    profile = load_profile()
    job = {
        "title": "React Developer",
        "description": "React, JavaScript, TypeScript, Redux",
        "location": "Pune",
        "min_experience": 4,
        "max_experience": 6,
        "workplace_type": "Hybrid"
    }

    result = calculate_job_score(job, profile)

    assert result["status"] == "potential"
    assert result["breakdown"]["experience"] == 12

def test_india_remote_location_is_eligible():
    from matching.scorer import calculate_location_compatibility

    profile = {"preferred_locations": ["Remote", "Noida", "Pune"]}

    score, eligible, reason = calculate_location_compatibility(
        "India", "Remote", profile
    )

    assert score == 10
    assert eligible is True


def test_us_remote_location_is_rejected():
    from matching.scorer import calculate_location_compatibility

    profile = {"preferred_locations": ["Remote", "Noida", "Pune"]}

    score, eligible, reason = calculate_location_compatibility(
        "United States", "Remote", profile
    )

    assert score == 0
    assert eligible is False


def test_anywhere_remote_requires_verification():
    from matching.scorer import calculate_location_compatibility

    profile = {"preferred_locations": ["Remote", "Noida", "Pune"]}

    score, eligible, reason = calculate_location_compatibility(
        "Anywhere", "Remote", profile
    )

    assert score == 4
    assert eligible is True


def test_unspecified_remote_requires_verification():
    from matching.scorer import calculate_location_compatibility

    profile = {"preferred_locations": ["Remote", "Noida", "Pune"]}

    score, eligible, reason = calculate_location_compatibility(
        "", "Remote", profile
    )

    assert score == 4
    assert eligible is True

def test_mexico_remote_role_is_rejected_for_india_candidate():
    profile = load_profile()
    job = {
        "title": "Frontend Developer",
        "description": "React, TypeScript, JavaScript and CSS",
        "location": "Mexico",
        "min_experience": 3,
        "max_experience": 5,
        "workplace_type": "Remote"
    }

    result = calculate_job_score(job, profile)

    assert result["status"] == "rejected"
    assert any("mexico" in reason.lower() for reason in result["rejection_reasons"])


def test_india_wide_frontend_role_goes_to_manual_review():
    profile = load_profile()
    job = {
        "title": "Software Engineer, Frontend (React)",
        "description": "React, TypeScript, JavaScript, HTML and CSS",
        "location": "India",
        "min_experience": 3,
        "max_experience": 5,
        "workplace_type": ""
    }

    result = calculate_job_score(job, profile)

    assert result["status"] == "potential"
    assert result["matched"] is True
    assert result["breakdown"]["location"] == 6
    assert any("India-wide" in reason for reason in result["match_reasons"])


def test_internship_title_is_excluded_from_experienced_shortlist():
    profile = load_profile()
    job = {
        "title": "Frontend Engineer - Internship",
        "description": "React, TypeScript, JavaScript and CSS",
        "location": "India",
        "min_experience": None,
        "max_experience": None,
        "workplace_type": ""
    }

    result = calculate_job_score(job, profile)

    assert result["status"] == "rejected"
    assert "Excluded role category: internship" in result["rejection_reasons"]


def test_internship_employment_type_is_excluded():
    profile = load_profile()
    job = {
        "title": "Frontend Developer",
        "description": "React, TypeScript, JavaScript and CSS",
        "location": "Pune",
        "min_experience": None,
        "max_experience": None,
        "workplace_type": "Onsite",
        "employment_type": "Internship"
    }

    result = calculate_job_score(job, profile)

    assert result["status"] == "rejected"
    assert "Excluded role category: internship" in result["rejection_reasons"]

def test_staff_software_engineer_frontend_role_is_excluded():
    profile = load_profile()
    job = {
        "title": "Staff Software Engineer - Frontend",
        "description": "React, TypeScript, JavaScript, HTML and CSS",
        "location": "India",
        "min_experience": None,
        "max_experience": None,
        "workplace_type": ""
    }

    result = calculate_job_score(job, profile)

    assert result["status"] == "rejected"
    assert "Excluded role category: staff software engineer" in result["rejection_reasons"]

