"""Configuration helpers for the opt-in auto-apply workflow."""

from __future__ import annotations

import json
from copy import deepcopy
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]

DEFAULT_APPLICANT_PATH = PROJECT_ROOT / "config" / "applicant.json"
DEFAULT_PROFILE_PATH = PROJECT_ROOT / "config" / "profile.json"
DEFAULT_AUTO_APPLY_CONFIG = PROJECT_ROOT / "config" / "auto_apply.json"
DEFAULT_AUTOMATION_DB = PROJECT_ROOT / "data" / "automation.db"
DEFAULT_TRACKER_DB = PROJECT_ROOT / "data" / "job_tracker.db"

SLOTS = ("morning", "afternoon", "evening")

DEFAULT_SETTINGS = {
    "dry_run": True,
    "automation_db": str(DEFAULT_AUTOMATION_DB),
    "tracker_db": str(DEFAULT_TRACKER_DB),
    "applicant": str(DEFAULT_APPLICANT_PATH),
    "matching_profile": str(DEFAULT_PROFILE_PATH),
    "schedule": {
        "naukri": {
            "morning": "09:00",
            "afternoon": "13:00",
            "evening": "18:00",
        },
        "linkedin": {
            "morning": "10:00",
            "afternoon": "14:00",
            "evening": "19:00",
        },
        "post": "21:00",
    },
    "naukri": {
        "enabled": True,
        "daily_limit": 50,
        "slots": {"morning": 30, "afternoon": 10, "evening": 10},
        "keywords": [],
        "locations": [],
        "max_posted_age_days": 7,
        "require_known_age": False,
        "require_title_match": True,
        "delay_seconds": 3,
        "user_data_dir": str(PROJECT_ROOT / "data" / "browser_profiles" / "naukri"),
        "max_searches": 8,
    },
    "linkedin": {
        "enabled": True,
        "daily_limit": 20,
        "slots": {"morning": 8, "afternoon": 8, "evening": 4},
        "keywords": [],
        "locations": [],
        "easy_apply_only": True,
        "max_posted_age_days": 3,
        "min_posted_age_days": 1,
        "require_known_age": True,
        "require_title_match": True,
        "delay_seconds": 4,
        "user_data_dir": str(PROJECT_ROOT / "data" / "browser_profiles" / "linkedin"),
        "max_searches": 8,
    },
    "posting": {
        "enabled": True,
        "topics": [],
        "hashtags": [],
        "cooldown_days": 7,
        "user_data_dir": str(PROJECT_ROOT / "data" / "browser_profiles" / "linkedin"),
    },
}


def _deep_merge(base: dict, override: dict) -> dict:
    result = deepcopy(base)
    for key, value in (override or {}).items():
        if isinstance(value, dict) and isinstance(result.get(key), dict):
            result[key] = _deep_merge(result[key], value)
        else:
            result[key] = deepcopy(value)
    return result


def resolve_path(value: str | Path | None, base: Path | None = None) -> Path | None:
    """Resolve a configured path relative to the project root unless absolute."""
    if not value:
        return None
    path = Path(value).expanduser()
    if path.is_absolute():
        return path
    return (base or PROJECT_ROOT) / path


def load_json(path: str | Path, default: dict | None = None) -> dict:
    file_path = resolve_path(path) or Path(path)
    if not file_path.is_file():
        return deepcopy(default or {})
    try:
        payload = json.loads(file_path.read_text(encoding="utf-8"))
    except (OSError, ValueError, json.JSONDecodeError):
        return deepcopy(default or {})
    return payload if isinstance(payload, dict) else deepcopy(default or {})


def load_settings(path: str | Path | None = None) -> dict:
    """Load auto-apply settings, layering user overrides over safe defaults."""
    config_path = resolve_path(path) if path else DEFAULT_AUTO_APPLY_CONFIG
    user = load_json(config_path) if config_path and config_path.is_file() else {}
    settings = _deep_merge(DEFAULT_SETTINGS, user)
    for key in ("automation_db", "tracker_db", "applicant", "matching_profile"):
        settings[key] = str(resolve_path(settings.get(key)))
    for portal in ("naukri", "linkedin"):
        user_data_dir = resolve_path(settings[portal].get("user_data_dir"))
        settings[portal]["user_data_dir"] = str(user_data_dir)
    posting_dir = resolve_path(settings["posting"].get("user_data_dir"))
    settings["posting"]["user_data_dir"] = str(posting_dir)
    return settings


def portal_settings(settings: dict, portal: str) -> dict:
    """Return settings for one portal with project-relative paths resolved."""
    if portal not in ("naukri", "linkedin"):
        raise ValueError(f"Unknown portal: {portal}")
    config = _deep_merge(DEFAULT_SETTINGS[portal], settings.get(portal) or {})
    user_data_dir = resolve_path(config.get("user_data_dir"))
    config["user_data_dir"] = str(user_data_dir)
    return config


def slot_limit(settings: dict, portal: str, slot: str) -> int:
    """Return the configured per-slot cap for a portal."""
    if slot not in SLOTS:
        raise ValueError(f"Unknown slot: {slot}")
    limits = portal_settings(settings, portal).get("slots") or {}
    try:
        return max(0, int(limits.get(slot, 0)))
    except (TypeError, ValueError):
        return 0


def keywords_for(matching_profile: dict, config: dict) -> list[str]:
    """Use configured search keywords, falling back to the target roles."""
    keywords = [
        str(item).strip()
        for item in (config.get("keywords") or [])
        if str(item).strip()
    ]
    if keywords:
        return list(dict.fromkeys(keywords))
    roles = [
        str(item).strip()
        for item in (
            matching_profile.get("target_roles")
            or matching_profile.get("skills")
            or []
        )
        if str(item).strip()
    ]
    return list(dict.fromkeys(roles))[:6]


def locations_for(matching_profile: dict, config: dict) -> list[str]:
    """Use configured locations, falling back to the candidate's preferences."""
    locations = [
        str(item).strip()
        for item in (config.get("locations") or [])
        if str(item).strip()
    ]
    if locations:
        return list(dict.fromkeys(locations))
    preferred = [
        str(item).strip()
        for item in (matching_profile.get("preferred_locations") or [])
        if str(item).strip()
    ]
    preferred = [item for item in preferred if item.lower() != "remote"]
    country = str(matching_profile.get("country") or "India").strip()
    result = []
    for item in [country, *preferred]:
        if item and item not in result:
            result.append(item)
    return result[:8]
