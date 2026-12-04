"""Assess whether recent job-discovery scans are healthy enough to trust."""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_ALERT_LOG = PROJECT_ROOT / "logs" / "scan_alerts.log"
DEFAULT_HEALTH_SNAPSHOT = PROJECT_ROOT / "data" / "scan_health_status.json"

DEFAULT_STALE_HOURS = 36
DEFAULT_MAX_FAILURE_RATIO = 0.5
DEFAULT_LOOKBACK_RUNS = 10


def parse_timestamp(value) -> datetime | None:
    if not value:
        return None
    try:
        parsed = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except ValueError:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed


def _age_hours(since: datetime | None, now: datetime) -> float | None:
    if since is None:
        return None
    return round((now - since).total_seconds() / 3600, 1)


def _rate(part: int, whole: int) -> float:
    return round(part / whole, 3) if whole else 0.0


def _aggregate_failures(failures, included_scan_ids):
    grouped = {}
    for item in failures or []:
        if not isinstance(item, dict):
            continue
        scan_id = str(item.get("scan_id") or "")
        if included_scan_ids and scan_id and scan_id not in included_scan_ids:
            continue
        company = str(item.get("company") or "Unknown company").strip()
        if not company:
            continue
        entry = grouped.setdefault(
            company,
            {"company": company, "ats": "", "count": 0, "last_error": ""},
        )
        entry["count"] += 1
        entry["ats"] = str(item.get("ats") or entry["ats"])
        entry["last_error"] = str(item.get("error") or entry["last_error"])
    return sorted(
        grouped.values(),
        key=lambda item: (-item["count"], item["company"].lower()),
    )


def evaluate_scan_health(
    runs,
    *,
    failures=None,
    now: datetime | None = None,
    stale_hours: float = DEFAULT_STALE_HOURS,
    max_failure_ratio: float = DEFAULT_MAX_FAILURE_RATIO,
    lookback: int = DEFAULT_LOOKBACK_RUNS,
) -> dict:
    """Return a dashboard-friendly health verdict for recent scans.

    A run counts as *good* when it fetched at least one job and no more than
    ``max_failure_ratio`` of its companies failed to respond. Manual entries
    and rows without a real company scan are ignored.
    """
    now = now or datetime.now(timezone.utc)
    if now.tzinfo is None:
        now = now.replace(tzinfo=timezone.utc)

    relevant = [
        run for run in (runs or [])
        if isinstance(run, dict)
        and str(run.get("scan_status") or "").lower() != "manual"
        and int(run.get("companies_scanned") or 0) > 0
    ]
    relevant.sort(
        key=lambda run: parse_timestamp(
            run.get("completed_at") or run.get("started_at")
        ) or datetime.min.replace(tzinfo=timezone.utc),
        reverse=True,
    )
    relevant = relevant[: max(1, int(lookback))]

    if not relevant:
        return {
            "state": "idle",
            "alert": False,
            "message": "No discovery scans have been recorded yet.",
            "recommendation": "Run a scan from the dashboard to start tracking pipeline health.",
            "total_runs": 0,
            "good_runs": 0,
            "success_rate": 0.0,
            "consecutive_empty_runs": 0,
            "last_good_at": None,
            "last_run_at": None,
            "age_hours": None,
            "stale_hours": stale_hours,
            "top_failing_companies": _aggregate_failures(failures, set()),
        }

    def is_good(run: dict) -> bool:
        companies = int(run.get("companies_scanned") or 0)
        failed = int(run.get("fetch_failures") or 0)
        fetched = int(run.get("fetched_jobs") or 0)
        return fetched > 0 and companies > 0 and (failed / companies) <= max_failure_ratio

    def is_empty(run: dict) -> bool:
        return int(run.get("fetched_jobs") or 0) <= 0

    good_runs = [run for run in relevant if is_good(run)]
    last_good = good_runs[0] if good_runs else None
    newest = relevant[0]

    last_good_at = (
        last_good.get("completed_at") or last_good.get("started_at")
        if last_good else None
    )
    last_good_dt = parse_timestamp(last_good_at)
    age_hours = _age_hours(last_good_dt, now)
    last_run_at = newest.get("completed_at") or newest.get("started_at")

    consecutive_empty = 0
    for run in relevant:
        if not is_empty(run):
            break
        consecutive_empty += 1

    success_rate = _rate(len(good_runs), len(relevant))
    newest_companies = int(newest.get("companies_scanned") or 0)
    newest_failures = int(newest.get("fetch_failures") or 0)
    newest_ratio = newest_failures / newest_companies if newest_companies else 0.0

    if consecutive_empty >= 2 or (consecutive_empty >= 1 and len(relevant) == 1):
        state = "failing"
        message = (
            f"{consecutive_empty} consecutive scan(s) fetched zero jobs. "
            "Discovery is not producing anything to review."
        )
        recommendation = (
            "Check network/proxy access and the failing connectors below. "
            "Do not increase auto-apply volume until scans recover."
        )
    elif last_good is None or (age_hours is not None and age_hours > stale_hours):
        state = "stale"
        message = (
            "No usable scan inside the health window."
            if last_good is None
            else f"Last usable scan was {age_hours:g} hours ago."
        )
        recommendation = (
            "Run a scan now and review the failure list. A stale pipeline means "
            "new roles are not being discovered."
        )
    elif newest_ratio > max_failure_ratio or success_rate < 0.5:
        state = "degraded"
        message = (
            f"Latest scan fetched jobs but {newest_failures}/{newest_companies} "
            f"companies failed ({newest_ratio:.0%})."
        )
        recommendation = (
            "Retry the failing companies and confirm their board slugs still exist."
        )
    else:
        state = "healthy"
        message = (
            f"Last usable scan was {age_hours:g} hours ago; "
            f"{len(good_runs)}/{len(relevant)} recent runs produced jobs."
        )
        recommendation = "No action needed. Keep the daily scan running."

    included_ids = {
        str(run.get("scan_id") or "") for run in relevant if run.get("scan_id")
    }
    return {
        "state": state,
        "alert": state in ("failing", "stale"),
        "message": message,
        "recommendation": recommendation,
        "total_runs": len(relevant),
        "good_runs": len(good_runs),
        "success_rate": success_rate,
        "consecutive_empty_runs": consecutive_empty,
        "last_good_at": last_good_at,
        "last_run_at": last_run_at,
        "age_hours": age_hours,
        "stale_hours": stale_hours,
        "top_failing_companies": _aggregate_failures(failures, included_ids),
    }


def format_health_line(health: dict) -> str:
    return (
        f"Scan health: {str(health.get('state', 'unknown')).upper()} - "
        f"{health.get('message', '')}"
    )


def write_health_snapshot(health: dict, path: str | Path | None = None) -> Path:
    target = Path(path or DEFAULT_HEALTH_SNAPSHOT)
    target.parent.mkdir(parents=True, exist_ok=True)
    temporary = target.with_suffix(target.suffix + ".tmp")
    temporary.write_text(
        json.dumps(health, indent=2, ensure_ascii=False, default=str),
        encoding="utf-8",
    )
    temporary.replace(target)
    return target


def append_alert(
    health: dict,
    *,
    path: str | Path | None = None,
    now: datetime | None = None,
) -> Path | None:
    """Append one line to the local alert log when a scan needs attention."""
    if not health.get("alert"):
        return None
    target = Path(path or DEFAULT_ALERT_LOG)
    target.parent.mkdir(parents=True, exist_ok=True)
    stamp = (now or datetime.now(timezone.utc)).isoformat(timespec="seconds")
    line = (
        f"{stamp} | {str(health.get('state', 'unknown')).upper()} | "
        f"{health.get('message', '')} | {health.get('recommendation', '')}\n"
    )
    with target.open("a", encoding="utf-8") as handle:
        handle.write(line)
    return target
