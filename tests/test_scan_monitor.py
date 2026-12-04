import json

from scripts import scan_monitor


def test_missing_scan_status_defaults_to_idle(tmp_path, monkeypatch):
    monkeypatch.setattr(scan_monitor, "STATUS_PATH", tmp_path / "status.json")

    status = scan_monitor.read_scan_status()

    assert status["state"] == "idle"
    assert "No scan" in status["message"]


def test_scan_status_reads_completed_result(tmp_path, monkeypatch):
    path = tmp_path / "status.json"
    path.write_text(json.dumps({
        "state": "completed",
        "message": "Scan finished successfully.",
        "exit_code": 0,
    }), encoding="utf-8")
    monkeypatch.setattr(scan_monitor, "STATUS_PATH", path)

    status = scan_monitor.read_scan_status()

    assert status["state"] == "completed"
    assert status["exit_code"] == 0
    assert not scan_monitor.scan_is_active(status)


def test_running_status_is_marked_interrupted_when_pid_is_gone(tmp_path, monkeypatch):
    path = tmp_path / "status.json"
    path.write_text(json.dumps({
        "state": "running",
        "pid": 99999999,
        "message": "Running",
    }), encoding="utf-8")
    monkeypatch.setattr(scan_monitor, "STATUS_PATH", path)
    monkeypatch.setattr(scan_monitor, "_pid_is_alive", lambda pid: False)

    status = scan_monitor.read_scan_status()

    assert status["state"] == "interrupted"
    assert "no longer running" in status["message"]


def test_scan_log_tail_returns_only_latest_lines(tmp_path, monkeypatch):
    path = tmp_path / "scan.log"
    path.write_text("\n".join(f"line {i}" for i in range(40)), encoding="utf-8")
    monkeypatch.setattr(scan_monitor, "LOG_PATH", path)

    output = scan_monitor.read_scan_log_tail(5)

    assert output.splitlines() == [f"line {i}" for i in range(35, 40)]
