"""Run the live scanner while recording dashboard-visible status and output."""
import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from scripts.scan_monitor import LOG_PATH, STATUS_PATH


def now():
    return datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")


def write_status(**updates):
    STATUS_PATH.parent.mkdir(parents=True, exist_ok=True)
    current = {}
    try:
        current = json.loads(STATUS_PATH.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        pass
    current.update(updates)
    current["updated_at"] = now()
    temporary = STATUS_PATH.with_suffix(".tmp")
    temporary.write_text(json.dumps(current, indent=2), encoding="utf-8")
    temporary.replace(STATUS_PATH)


def main():
    scanner = PROJECT_ROOT / "scripts" / "test_live_matching.py"
    started = now()
    write_status(
        state="running",
        pid=__import__("os").getpid(),
        started_at=started,
        finished_at="",
        exit_code=None,
        message="Scanner is running. This panel refreshes automatically.",
    )
    LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
    print("Starting live job discovery scan...", flush=True)
    try:
        with LOG_PATH.open("w", encoding="utf-8", errors="replace") as log:
            process = subprocess.Popen(
                [sys.executable, "-u", str(scanner)],
                cwd=str(PROJECT_ROOT),
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                encoding="utf-8",
                errors="replace",
                bufsize=1,
            )
            for line in process.stdout:
                print(line, end="", flush=True)
                log.write(line)
                log.flush()
            exit_code = process.wait()
        state = "completed" if exit_code == 0 else "failed"
        message = (
            "Scan finished successfully."
            if exit_code == 0
            else f"Scan failed with exit code {exit_code}. Review the output below."
        )
        write_status(
            state=state,
            pid=None,
            finished_at=now(),
            exit_code=exit_code,
            message=message,
        )
        print("\n" + message, flush=True)
        return exit_code
    except Exception as error:
        message = f"Could not run scanner: {error}"
        write_status(
            state="failed",
            pid=None,
            finished_at=now(),
            exit_code=1,
            message=message,
        )
        print(message, flush=True)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
