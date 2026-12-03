"""Conservative text guards for browser-driven applications.

These helpers never try to solve a challenge.  They only recognise pages that
must be handed back to the human account owner.
"""

from __future__ import annotations

import re

from matching.scorer import normalize

CHALLENGE_PATTERNS = (
    "verify you are human",
    "verification you are human",
    "unusual traffic",
    "captcha",
    "are you a robot",
    "security check",
    "confirm you are a person",
    "access denied",
    "request blocked",
    "press and hold",
)

LOGIN_PATTERNS = (
    "sign in to continue",
    "log in to continue",
    "login to continue",
    "sign in to apply",
    "log in to apply",
    "login to apply",
    "please sign in",
    "please log in",
    "please login",
    "you must be signed in",
    "you must be logged in",
    "authentication required",
    "session has expired",
)

QUOTA_PATTERNS = (
    "daily application limit",
    "application limit reached",
    "applied jobs limit",
    "max daily applications",
    "maximum number of applications",
    "no more applications",
    "you have reached the limit",
    "you've reached the limit",
)

ALREADY_APPLIED_PATTERNS = (
    "already applied",
    "you applied to this job",
    "application already submitted",
    "previously applied",
)

SUCCESS_PATTERNS = (
    "application submitted",
    "application was submitted",
    "successfully applied",
    "application sent successfully",
    "we received your application",
    "your application is in",
)

LOGIN_URL_MARKERS = (
    "/login",
    "/nlogin",
    "/signin",
    "/authwall",
    "/checkpoint",
)


def is_login_url(url: str | None) -> bool:
    """Detect an authentication redirect before scraping an empty page."""
    value = str(url or "").lower()
    return any(marker in value for marker in LOGIN_URL_MARKERS)


def flatten(text: str | None) -> str:
    """Lower-case and collapse whitespace for robust phrase matching."""
    normalized = normalize(text or "")
    return re.sub(r"\s+", " ", normalized).strip()


def has_any(text: str | None, patterns: tuple[str, ...]) -> bool:
    haystack = flatten(text)
    return any(pattern in haystack for pattern in patterns if pattern)


def classify_page_state(text: str | None) -> str:
    """Return one of: challenge, login_required, quota_reached,
    already_applied, success, ok."""
    if has_any(text, CHALLENGE_PATTERNS):
        return "challenge"
    if has_any(text, LOGIN_PATTERNS):
        return "login_required"
    if has_any(text, QUOTA_PATTERNS):
        return "quota_reached"
    if has_any(text, ALREADY_APPLIED_PATTERNS):
        return "already_applied"
    if has_any(text, SUCCESS_PATTERNS):
        return "success"
    return "ok"


def is_blocked_state(state: str) -> bool:
    """True when automation must stop for this run."""
    return state in ("challenge", "login_required", "quota_reached")


def is_terminal_state(state: str) -> bool:
    """True when no further application steps should be attempted."""
    return state in (
        "challenge",
        "login_required",
        "quota_reached",
        "already_applied",
        "success",
    )
