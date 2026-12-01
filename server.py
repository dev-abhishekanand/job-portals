import http.server
import json
import os
import subprocess
import urllib.parse
import webbrowser
from datetime import datetime

PORT = 3847
BASE_DIR = os.path.dirname(os.path.abspath(__file__))

ALLOWED_COMMANDS = {
    "git_sync": 'git add -A && git commit -m "Update daily job tracker & action queue" && git push',
    "gmail_sync": 'python sync_gmail_alerts.py',
    "open_naukri": 'start "" "https://www.naukri.com/mnjuser/profile"',
    "open_linkedin_posts": 'start "" "https://www.linkedin.com/search/results/content/?keywords=React%20%22Immediate%20Joiner%22&datePosted=%22past-week%22"',
    "open_linkedin_settings": 'start "" "https://www.linkedin.com/jobs/application-settings/"',
}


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


DIST_DIR = os.path.join(BASE_DIR, "dist")


class DashboardHandler(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        serve_dir = DIST_DIR if os.path.exists(os.path.join(DIST_DIR, "index.html")) else BASE_DIR
        super().__init__(*args, directory=serve_dir, **kwargs)

    def _send_json(self, status, payload):
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)
        if parsed.path == "/":
            if os.path.exists(os.path.join(DIST_DIR, "index.html")):
                self.path = "/index.html"
            else:
                self.path = "/daily_dashboard.html"
            return super().do_GET()
        if parsed.path == "/api/state":
            state = {
                "applied_jobs": read_json("applied_jobs.json", []),
                "action_queue": read_json("action_queue.json", []),
                "posts_queue": read_json("posts_queue.json", []),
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
            for item in queue:
                if item.get("id") == item_id:
                    item["done"] = not item.get("done", False)
                    if item["done"] and item.get("type") == "apply":
                        applied = read_json("applied_jobs.json", [])
                        if not any(j.get("url") == item.get("url") for j in applied):
                            applied.append({
                                "portal": item.get("portal"),
                                "title": item.get("title"),
                                "company": item.get("company"),
                                "location": item.get("location", ""),
                                "url": item.get("url"),
                                "status": "Submitted (Manual)",
                                "date": datetime.now().strftime("%Y-%m-%d"),
                            })
                            write_json("applied_jobs.json", applied)
            write_json("action_queue.json", queue)
            return self._send_json(200, {"ok": True})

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

        if parsed.path == "/api/run":
            cmd_key = data.get("command")
            if cmd_key not in ALLOWED_COMMANDS:
                return self._send_json(400, {"ok": False, "error": "Unknown command"})
            cmd_str = ALLOWED_COMMANDS[cmd_key]
            # Launch in a visible Command Prompt window when running shell tasks
            if cmd_key in ("git_sync", "gmail_sync"):
                subprocess.Popen(
                    ["cmd", "/c", "start", "cmd", "/k", f"cd /d \"{BASE_DIR}\" && {cmd_str}"],
                    shell=False,
                )
            else:
                subprocess.Popen(["cmd", "/c", cmd_str], shell=False)
            return self._send_json(200, {"ok": True, "launched": cmd_key})

        return self._send_json(404, {"ok": False, "error": "Not found"})


if __name__ == "__main__":
    print(f"Daily Action Dashboard running at http://localhost:{PORT}")
    webbrowser.open(f"http://localhost:{PORT}")
    http.server.ThreadingHTTPServer(("127.0.0.1", PORT), DashboardHandler).serve_forever()
