from datetime import datetime, timedelta, timezone
import json

from tracking.scan_health import (
    append_alert,
    evaluate_scan_health,
    format_health_line,
    write_health_snapshot,
)

NOW = datetime(2026, 12, 4, 12, 0, tzinfo=timezone.utc)


def make_run(scan_id, hours_ago, companies=10, fetched=100, failures=0, status=None):
    stamp = (NOW - timedelta(hours=hours_ago)).isoformat(timespec="seconds")
    if status is None:
        status = "failed" if fetched == 0 and failures else (
            "partial" if failures else "success"
        )
    return {
        "scan_id": scan_id,
        "started_at": stamp,
        "completed_at": stamp,
        "companies_scanned": companies,
        "fetch_failures": failures,
        "fetched_jobs": fetched,
        "new_jobs": max(0, fetched // 10),
        "scan_status": status,
    }


def test_idle_when_no_real_scans_exist():
    health = evaluate_scan_health([], now=NOW)

    assert health["state"] == "idle"
    assert health["alert"] is False
    assert "No discovery scans" in health["message"]


def test_healthy_pipeline_has_no_alert():
    runs = [
        make_run("a", 2),
        make_run("b", 26, failures=1),
        make_run("c", 50),
    ]

    health = evaluate_scan_health(runs, now=NOW)

    assert health["state"] == "healthy"
    assert health["alert"] is False
    assert health["good_runs"] == 3
    assert health["consecutive_empty_runs"] == 0


def test_stale_pipeline_when_last_good_scan_is_old():
    runs = [
        make_run("old", 48),
        make_run("newer", 40),
    ]

    health = evaluate_scan_health(runs, now=NOW, stale_hours=36)

    assert health["state"] == "stale"
    assert health["alert"] is True
    assert health["age_hours"] == 40


def test_failing_pipeline_after_consecutive_empty_runs():
    runs = [
        make_run("a", 1, fetched=0, failures=10),
        make_run("b", 5, fetched=0, failures=10),
        make_run("c", 20),
    ]

    health = evaluate_scan_health(runs, now=NOW)

    assert health["state"] == "failing"
    assert health["alert"] is True
    assert health["consecutive_empty_runs"] == 2
    assert "zero jobs" in health["message"]


def test_degraded_pipeline_when_latest_scan_has_many_failures():
    runs = [
        make_run("a", 1, companies=10, fetched=100, failures=8),
        make_run("b", 20),
    ]

    health = evaluate_scan_health(runs, now=NOW)

    assert health["state"] == "degraded"
    assert health["alert"] is False
    assert "8/10" in health["message"]


def test_failure_details_are_aggregated_for_recent_runs_only():
    runs = [
        make_run("recent", 1),
        make_run("older", 10),
    ]
    failures = [
        {"scan_id": "recent", "company": "Acme", "ats": "greenhouse", "error": "HTTP 503"},
        {"scan_id": "recent", "company": "Acme", "ats": "greenhouse", "error": "HTTP 503"},
        {"scan_id": "recent", "company": "Beta", "ats": "lever", "error": "HTTP 404"},
        {"scan_id": "not-included", "company": "Gamma", "ats": "ashby", "error": "timeout"},
    ]

    health = evaluate_scan_health(runs, failures=failures, now=NOW)

    assert [item["company"] for item in health["top_failing_companies"]] == ["Acme", "Beta"]
    assert health["top_failing_companies"][0]["count"] == 2


def test_manual_runs_are_ignored():
    manual = make_run("manual", 1, companies=0, fetched=1, status="manual")
    manual["companies_scanned"] = 0

    health = evaluate_scan_health([manual], now=NOW)

    assert health["state"] == "idle"


def test_snapshot_and_alert_log_are_written(tmp_path):
    health = evaluate_scan_health(
        [make_run("a", 1, fetched=0, failures=10), make_run("b", 2, fetched=0, failures=10)],
        now=NOW,
    )

    snapshot = write_health_snapshot(health, tmp_path / "health.json")
    alert = append_alert(health, path=tmp_path / "alerts.log", now=NOW)

    assert json.loads(snapshot.read_text(encoding="utf-8"))["state"] == "failing"
    assert alert is not None
    assert "FAILING" in alert.read_text(encoding="utf-8")
    assert "Scan health: FAILING" in format_health_line(health)


def test_healthy_verdict_does_not_write_an_alert(tmp_path):
    health = evaluate_scan_health([make_run("a", 1)], now=NOW)

    assert append_alert(health, path=tmp_path / "alerts.log", now=NOW) is None
    assert not (tmp_path / "alerts.log").exists()
