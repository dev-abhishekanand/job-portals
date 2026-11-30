"""Read-only helpers for the local dashboard scan monitor."""
import json
import os
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
STATUS_PATH = PROJECT_ROOT / "data" / "dashboard_scan_status.json"
LOG_PATH = PROJECT_ROOT / "data" / "dashboard_scan.log"


def _pid_is_alive(pid):
    try:
        os.kill(int(pid), 0)
        return True
    except (OSError, TypeError, ValueError):
        return False


def read_scan_status():
    try:
        status = json.loads(STATUS_PATH.read_text(encoding="utf-8"))
        if not isinstance(status, dict):
            raise ValueError("Invalid scan status")
    except (OSError, ValueError, json.JSONDecodeError):
        return {
            "state": "idle",
            "message": "No scan has been started from this dashboard.",
            "updated_at": "",
        }
    if status.get("state") == "running" and not _pid_is_alive(status.get("pid")):
        status = dict(status)
        status["state"] = "interrupted"
        status["message"] = (
            "The scan process is no longer running. Check the output below, "
            "then start a new scan if needed."
        )
    return status


def scan_is_active(status=None):
    status = status if status is not None else read_scan_status()
    return status.get("state") == "running" and _pid_is_alive(status.get("pid"))


def read_scan_log_tail(max_lines=30):
    try:
        lines = LOG_PATH.read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return ""
    return "\n".join(lines[-max(1, min(int(max_lines), 100)):])
