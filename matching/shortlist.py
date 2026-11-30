"""Rank a small, explainable daily review queue from saved job matches."""

import json
from datetime import date, datetime, timezone


FRONTEND_TERMS = (
    "frontend", "front end", "react", "next.js", "next js",
    "javascript", "typescript", "ui developer", "ui engineer",
)


def _parse_date(value):
    if not value:
        return None
    text = str(value).strip()
    if not text:
        return None
    try:
        parsed = datetime.fromisoformat(text.replace("Z", "+00:00"))
        return parsed.date()
    except ValueError:
        try:
            return date.fromisoformat(text[:10])
        except ValueError:
            return None


def _normal(value):
    return " ".join(
        "".join(char.lower() if char.isalnum() else " " for char in str(value or "")).split()
    )


def _skills(job):
    try:
        value = json.loads(job.get("matched_skills") or "[]")
    except (TypeError, ValueError):
        return []
    return value if isinstance(value, list) else []


def _title_points(title, target_roles):
    normalized = _normal(title)
    for role in target_roles:
        target = _normal(role)
        if target and (normalized == target or target in normalized):
            return 25, "Title closely matches a target role"
    if any(term in normalized for term in FRONTEND_TERMS):
        return 21, "Frontend / React / Next.js role title"
    if "web developer" in normalized or "web engineer" in normalized:
        return 12, "Related web-development role"
    return 0, ""


def _location_points(location, preferred_locations):
    normalized = _normal(location)
    preferences = [_normal(item) for item in preferred_locations if _normal(item)]
    for preference in preferences:
        if preference in normalized:
            return 10, "Matches a preferred location"
    if "remote" in normalized and ("india" in normalized or "anywhere" in normalized):
        return 9, "Remote role with India / worldwide wording"
    if "india" in normalized:
        return 7, "India-wide role; confirm the exact city"
    if "remote" in normalized:
        return 5, "Remote role; confirm India eligibility"
    if not normalized:
        return 3, "Location is not specified"
    return 0, ""


def _freshness_points(job, today):
    published = _parse_date(job.get("published_at"))
    first_seen = _parse_date(job.get("first_seen_at"))
    effective = published or first_seen
    if effective is None:
        return 0, "Posting date unavailable"
    age = max(0, (today - effective).days)
    if age <= 3:
        points = 5
    elif age <= 7:
        points = 4
    elif age <= 14:
        points = 3
    elif age <= 30:
        points = 2
    elif age <= 60:
        points = 1
    else:
        points = 0
    label = "Posting date" if published else "First discovered"
    return points, f"{label}: {age} day(s) ago"


def build_daily_shortlist(jobs, profile=None, limit=12, today=None):
    """Return un-applied strong/potential jobs with transparent priority reasons.

    Priority is a review-order score, not a replacement for the scanner's
    eligibility/match score. Rejected and already-actioned jobs are excluded.
    """
    profile = profile if isinstance(profile, dict) else {}
    target_roles = profile.get("target_roles", [])
    preferred_locations = profile.get("preferred_locations", [])
    today = today or datetime.now(timezone.utc).date()
    ranked = []

    for job in jobs:
        if job.get("match_status") not in ("strong", "potential"):
            continue
        if job.get("application_status", "not_applied") != "not_applied":
            continue

        title_points, title_reason = _title_points(job.get("title"), target_roles)
        skills = _skills(job)
        # Manual entries do not pass through the scanner; avoid surfacing
        # unrelated ones unless their saved skill evidence supports the role.
        if title_points == 0 and not skills:
            continue
        denominator = max(1, min(len(profile.get("skills", [])), 6))
        skill_points = min(20, round(len(skills) / denominator * 20))
        location_points, location_reason = _location_points(
            job.get("location"), preferred_locations
        )
        freshness_points, freshness_reason = _freshness_points(job, today)
        try:
            match_score = max(0, min(100, int(job.get("score") or 0)))
        except (TypeError, ValueError):
            match_score = 0
        match_points = round(match_score * 0.40)
        priority = min(100, match_points + title_points + skill_points
                       + location_points + freshness_points)

        reasons = []
        if title_reason:
            reasons.append(title_reason)
        if skills:
            reasons.append(f"{len(skills)} profile skill(s) matched")
        else:
            reasons.append("No matched skills recorded; inspect description")
        if location_reason:
            reasons.append(location_reason)
        reasons.append(freshness_reason)
        if job.get("min_experience") is None and job.get("max_experience") is None:
            reasons.append("Experience requirement not stated; verify before applying")

        ranked.append({
            "job": job,
            "priority_score": priority,
            "match_score": match_score,
            "reasons": reasons,
            "matched_skills": skills,
        })

    ranked.sort(
        key=lambda item: (
            item["priority_score"],
            item["match_score"],
            str(item["job"].get("published_at") or item["job"].get("first_seen_at") or ""),
        ),
        reverse=True,
    )
    return ranked[:max(0, int(limit))]
