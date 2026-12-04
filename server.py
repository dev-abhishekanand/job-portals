import http.server
import json
import os
import re
import subprocess
import sys
import tempfile
import threading
import urllib.parse
import webbrowser
from datetime import datetime, timedelta

PORT = 3847
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
if sys.stdout is None or sys.stderr is None:
    _log_file = open(os.path.join(BASE_DIR, "server.log"), "a", encoding="utf-8", buffering=1)
    if sys.stdout is None:
        sys.stdout = _log_file
    if sys.stderr is None:
        sys.stderr = _log_file
DIST_DIR = os.path.join(BASE_DIR, "dist")
_CATCHUP_STATE = {"running": False, "last_result": None}

ALLOWED_COMMANDS = {
    "git_sync": 'git add -A && git commit -m "Update daily job tracker, follow-ups & action queue" && git push',
    "gmail_sync": "python sync_gmail_alerts.py",
    "run_catchup": "python daily_runner.py --force",
    "open_naukri": 'start "" "https://www.naukri.com/mnjuser/profile"',
    "open_linkedin_posts": 'start "" "https://www.linkedin.com/search/results/content/?keywords=React%20%22Immediate%20Joiner%22&datePosted=%22past-week%22"',
    "open_linkedin_settings": 'start "" "https://www.linkedin.com/jobs/application-settings/"',
    "open_overdue_portals": 'start "" "https://www.naukri.com/react-jobs?experience=3&jobAge=3" && start "" "https://www.linkedin.com/jobs/search/?keywords=React%20Developer&f_TPR=r86400&f_AL=true" && start "" "https://www.hirist.tech/k/reactjs-jobs" && start "" "https://cutshort.io/jobs/react-js-jobs"',
}


def canonical_url(url: str) -> str:
    if not url:
        return ""
    u = url.strip()
    li = re.search(r"linkedin\.com/(?:comm/)?jobs/view/(\d+)", u)
    if li:
        return f"https://www.linkedin.com/jobs/view/{li.group(1)}/"
    ind = re.search(r"indeed\.com/.*[?&]jk=([a-zA-Z0-9]+)", u)
    if ind:
        return f"https://in.indeed.com/viewjob?jk={ind.group(1)}"
    parsed = urllib.parse.urlparse(u)
    return f"{parsed.scheme}://{parsed.netloc}{parsed.path}".rstrip("/")


def normalize_company(company: str) -> str:
    c = (company or "").split("—")[0].split(" - ")[0].strip().lower()
    c = re.sub(r"\b(pvt\.?|private|ltd\.?|limited|inc\.?|llp|technologies|technology|solutions|services|india)\b", "", c)
    return re.sub(r"[^a-z0-9]+", " ", c).strip()


def normalize_title(title: str) -> str:
    t = (title or "").strip().lower()
    t = t.replace("react.js", "react").replace("reactjs", "react").replace("next.js", "nextjs")
    return re.sub(r"[^a-z0-9]+", " ", t).strip()


def job_dedupe_key(item: dict) -> tuple[str, str]:
    c_url = canonical_url(item.get("url", ""))
    ct = f"{normalize_company(item.get('company', ''))}::{normalize_title(item.get('title', ''))}"
    return (c_url, ct)


def is_duplicate(item: dict, existing: list) -> bool:
    c_url, ct = job_dedupe_key(item)
    for ex in existing:
        ex_url, ex_ct = job_dedupe_key(ex)
        if ct and "::" in ct and ct != "::" and ct == ex_ct:
            return True
        if c_url and c_url == ex_url and "instahyre.com/candidate/opportunities" not in c_url:
            return True
    return False


def read_json(filename, default):
    path = os.path.join(BASE_DIR, filename)
    if not os.path.exists(path):
        return default
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def write_json(filename, data):
    path = os.path.join(BASE_DIR, filename)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)


class DashboardHandler(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        serve_dir = DIST_DIR if os.path.exists(os.path.join(DIST_DIR, "index.html")) else BASE_DIR
        super().__init__(*args, directory=serve_dir, **kwargs)

    def _send_cors_headers(self):
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")

    def do_OPTIONS(self):
        self.send_response(204)
        self._send_cors_headers()
        self.end_headers()

    def _send_json(self, status, payload):
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self._send_cors_headers()
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)
        if parsed.path == "/":
            self.path = "/index.html" if os.path.exists(os.path.join(DIST_DIR, "index.html")) else "/daily_dashboard.html"
            return super().do_GET()
        if parsed.path == "/api/state":
            state = {
                "applied_jobs": read_json("applied_jobs.json", []),
                "action_queue": read_json("action_queue.json", []),
                "followup_queue": read_json("followup_queue.json", []),
                "closed_jobs": read_json("closed_jobs.json", []),
                "posts_queue": read_json("posts_queue.json", []),
                "catchup_state": read_json("last_run_state.json", {"date": "", "completed": [], "pending_browser_waves": []}),
                "catchup_running": _CATCHUP_STATE["running"],
                "catchup_last_result": _CATCHUP_STATE["last_result"],
                "updated_at": datetime.now().strftime("%Y-%m-%d %H:%M"),
            }
            return self._send_json(200, state)
        return super().do_GET()

    def do_POST(self):
        parsed = urllib.parse.urlparse(self.path)
        length = int(self.headers.get("Content-Length", 0))
        raw = self.rfile.read(length).decode("utf-8") if length > 0 else "{}"
        data = json.loads(raw)

        if parsed.path == "/api/queue/toggle":
            item_id = data.get("id")
            queue = read_json("action_queue.json", [])
            followups = read_json("followup_queue.json", [])
            remaining = []
            today = datetime.now().strftime("%Y-%m-%d")
            due = (datetime.now() + timedelta(days=3)).strftime("%Y-%m-%d")

            for item in queue:
                if item.get("id") == item_id:
                    item["done"] = True
                    item["completed_at"] = today
                    item["follow_up_due"] = due
                    if not is_duplicate(item, followups):
                        followups.append(item)
                    applied = read_json("applied_jobs.json", [])
                    portal_label = "Direct Outreach" if item.get("type") == "outreach" else item.get("portal")
                    new_applied = {
                        "portal": portal_label,
                        "title": item.get("title"),
                        "company": item.get("company"),
                        "location": item.get("location", ""),
                        "url": canonical_url(item.get("url", "")) or item.get("url"),
                        "status": "Outreach Sent" if item.get("type") == "outreach" else "Submitted",
                        "date": today,
                    }
                    if not is_duplicate(new_applied, applied):
                        applied.append(new_applied)
                        write_json("applied_jobs.json", applied)
                else:
                    remaining.append(item)

            write_json("action_queue.json", remaining)
            write_json("followup_queue.json", followups)
            return self._send_json(200, {"ok": True})

        if parsed.path == "/api/followup/close":
            item_id = data.get("id")
            followups = [f for f in read_json("followup_queue.json", []) if f.get("id") != item_id]
            write_json("followup_queue.json", followups)
            return self._send_json(200, {"ok": True})

        if parsed.path == "/api/queue/close":
            item_id = data.get("id")
            queue = read_json("action_queue.json", [])
            closed = read_json("closed_jobs.json", [])
            remaining = []
            today = datetime.now().strftime("%Y-%m-%d")
            for item in queue:
                if item.get("id") == item_id:
                    item["closed_at"] = today
                    if not is_duplicate(item, closed):
                        closed.insert(0, item)
                else:
                    remaining.append(item)
            write_json("action_queue.json", remaining)
            write_json("closed_jobs.json", closed)
            return self._send_json(200, {"ok": True})

        if parsed.path == "/api/queue/add":
            item = data.get("item") or {}
            item["url"] = canonical_url(item.get("url", "")) or item.get("url", "")
            queue = read_json("action_queue.json", [])
            applied = read_json("applied_jobs.json", [])
            followups = read_json("followup_queue.json", [])
            if is_duplicate(item, queue + applied + followups):
                return self._send_json(200, {"ok": True, "duplicate": True})
            queue.insert(0, item)
            write_json("action_queue.json", queue)
            return self._send_json(200, {"ok": True, "duplicate": False})

        if parsed.path == "/api/draft/create":
            to_email = data.get("to", "").strip()
            subject = data.get("subject", "").strip()
            html_body = data.get("html_body", "").strip()
            resume_path = os.path.join(BASE_DIR, "Abhishek_Anand_Frontend_Resume.pdf")
            if not os.path.exists(resume_path):
                resume_path = os.path.join(BASE_DIR, "Abhishek_Anand_Resume.pdf")
            if not to_email or not html_body:
                return self._send_json(400, {"ok": False, "error": "Missing recipient or body"})
            with tempfile.NamedTemporaryFile("w", suffix=".html", delete=False, encoding="utf-8") as tf:
                tf.write(html_body)
                tmp_path = tf.name
            try:
                res = subprocess.run(
                    [
                        "gmail",
                        "mutate",
                        "create-draft",
                        "--to",
                        to_email,
                        "--subject",
                        subject,
                        "--body-file",
                        tmp_path,
                        "--html",
                        "--file",
                        resume_path,
                    ],
                    capture_output=True,
                    text=True,
                    encoding="utf-8",
                    shell=True,
                )
                ok = res.returncode == 0
                return self._send_json(200 if ok else 500, {"ok": ok, "output": res.stdout.strip() or res.stderr.strip()})
            finally:
                if os.path.exists(tmp_path):
                    os.remove(tmp_path)

        if parsed.path == "/api/jobs/status":
            url = data.get("url")
            new_status = data.get("status")
            applied = read_json("applied_jobs.json", [])
            for job in applied:
                if job.get("url") == url and (not data.get("title") or job.get("title") == data.get("title")):
                    job["status"] = new_status
                    break
            write_json("applied_jobs.json", applied)
            return self._send_json(200, {"ok": True})

        if parsed.path == "/api/scrape":
            from scrape_portals import run_scrape
            portal = (data.get("portal") or "all").lower()
            summary = run_scrape(portal)
            return self._send_json(200, {"ok": True, **summary})

        if parsed.path == "/api/catchup":
            if _CATCHUP_STATE["running"]:
                return self._send_json(200, {"ok": True, "started": False, "running": True})

            def _run_bg():
                _CATCHUP_STATE["running"] = True
                try:
                    import daily_runner
                    _CATCHUP_STATE["last_result"] = daily_runner.main(force=True)
                except Exception as e:
                    _CATCHUP_STATE["last_result"] = {"ok": False, "error": str(e)}
                finally:
                    _CATCHUP_STATE["running"] = False

            threading.Thread(target=_run_bg, daemon=True).start()
            return self._send_json(200, {"ok": True, "started": True, "running": True})

        if parsed.path == "/api/draft/all":
            import daily_runner
            drafted = daily_runner.draft_pending_outreach(max_drafts=10)
            return self._send_json(200, {"ok": True, "drafted": drafted})

        if parsed.path == "/api/run":
            cmd_key = data.get("command")
            if cmd_key not in ALLOWED_COMMANDS:
                return self._send_json(400, {"ok": False, "error": "Unknown command"})
            cmd_str = ALLOWED_COMMANDS[cmd_key]
            if cmd_key in ("git_sync", "gmail_sync"):
                subprocess.Popen(
                    ["cmd", "/c", "start", "cmd", "/k", f'cd /d "{BASE_DIR}" && {cmd_str}'],
                    shell=False,
                )
            else:
                subprocess.Popen(["cmd", "/c", cmd_str], shell=False)
            return self._send_json(200, {"ok": True, "launched": cmd_key})

        return self._send_json(404, {"ok": False, "error": "Not found"})


if __name__ == "__main__":
    def _startup_catchup():
        _CATCHUP_STATE["running"] = True
        try:
            import daily_runner
            _CATCHUP_STATE["last_result"] = daily_runner.main()
        except Exception as e:
            print(f"[Startup Catch-Up] {e}")
        finally:
            _CATCHUP_STATE["running"] = False

    threading.Thread(target=_startup_catchup, daemon=True).start()
    try:
        server = http.server.ThreadingHTTPServer(("127.0.0.1", PORT), DashboardHandler)
        print(f"Daily Action Dashboard running at http://localhost:{PORT}")
        if "--no-open" not in sys.argv:
            webbrowser.open(f"http://localhost:{PORT}")
        server.serve_forever()
    except OSError:
        print(f"Dashboard server is already running on http://localhost:{PORT}")
        if "--no-open" not in sys.argv:
            webbrowser.open(f"http://localhost:{PORT}")
