"""Retry helpers for flaky public job-board fetches.

Job boards occasionally return rate limits, temporary 5xx responses or
connection timeouts. Retrying those with exponential backoff keeps a single
bad response from turning an entire daily scan into a failure, while permanent
errors (bad board slug, malformed response) still fail immediately.
"""

from __future__ import annotations

import re
import time
from urllib.error import HTTPError

DEFAULT_ATTEMPTS = 3
DEFAULT_BASE_DELAY = 2.0
DEFAULT_MAX_DELAY = 30.0

# Status codes worth a second attempt. 401/403/404/422 and similar responses
# describe a configuration problem, not a transient outage.
RETRYABLE_STATUS = {408, 425, 429, 500, 502, 503, 504}
PERMANENT_STATUS = {400, 401, 403, 404, 410, 422}

_STATUS_PATTERN = re.compile(
    r"(?:HTTP|status(?:\s+code)?)[^0-9]{0,12}(\d{3})",
    re.IGNORECASE,
)


def status_from_error(error: BaseException) -> int | None:
    """Best-effort extraction of an HTTP status code from a connector error."""
    code = getattr(error, "code", None)
    if isinstance(code, int):
        return code
    match = _STATUS_PATTERN.search(str(error))
    if match:
        try:
            return int(match.group(1))
        except ValueError:
            return None
    return None


def is_retryable(error: BaseException) -> bool:
    """Return True when retrying the same fetch could reasonably succeed."""
    if isinstance(error, (ValueError, KeyError, TypeError)):
        return False

    if isinstance(error, HTTPError):
        return error.code in RETRYABLE_STATUS or error.code >= 500

    status = status_from_error(error)
    if status is not None:
        if status in PERMANENT_STATUS:
            return False
        return status in RETRYABLE_STATUS or status >= 500

    # Connection resets, DNS hiccups, timeouts and wrapped connector errors
    # are treated as transient by default.
    return True


def fetch_with_retry(
    fetch,
    *,
    attempts: int = DEFAULT_ATTEMPTS,
    base_delay: float = DEFAULT_BASE_DELAY,
    max_delay: float = DEFAULT_MAX_DELAY,
    sleep=time.sleep,
    on_retry=None,
):
    """Call ``fetch`` with exponential backoff for transient failures.

    ``on_retry(error, next_attempt, delay_seconds)`` is invoked before each
    sleep so callers can log progress or update a scan report.
    """
    attempts = max(1, int(attempts))
    base_delay = max(0.0, float(base_delay))
    max_delay = max(base_delay, float(max_delay))

    for attempt in range(1, attempts + 1):
        try:
            return fetch()
        except Exception as error:  # noqa: BLE001 - re-raised after policy check
            if attempt >= attempts or not is_retryable(error):
                raise
            delay = min(max_delay, base_delay * (2 ** (attempt - 1)))
            if on_retry is not None:
                on_retry(error, attempt + 1, delay)
            if delay > 0:
                sleep(delay)

    raise RuntimeError("fetch_with_retry exhausted without returning or raising")
