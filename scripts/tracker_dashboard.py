"""Private, local-only browser dashboard for the job application tracker."""

import argparse
import html
import secrets
import sys
from datetime import date
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse, urlsplit

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from tracking.store import APPLICATION_STATUSES, JobTracker


def esc(value):
    return html.escape(str(value or ""), quote=True)


def safe_link(value):
    try:
        parsed = urlsplit(str(value or ""))
        return esc(value) if parsed.scheme.lower() in ("http", "https") and parsed.netloc else "#"
    except ValueError:
        return "#"


def render_page(tracker, token, search="", status="all"):
    dashboard = tracker.application_dashboard()
    jobs = tracker.list_jobs(limit=1000)
    if status != "all" and status not in APPLICATION_STATUSES:
        status = "all"
    if status != "all":
        jobs = [job for job in jobs if job["application_status"] == status]
    needle = search.casefold().strip()
    if needle:
        jobs = [
            job for job in jobs
            if needle in " ".join(str(job.get(key) or "") for key in
                                  ("company", "title", "location", "notes")).casefold()
        ]

    labels = {
        "not_applied": "Not applied", "applied": "Applied",
        "assessment": "Assessment", "interview": "Interview",
        "offer": "Offer", "rejected": "Rejected", "withdrawn": "Withdrawn",
    }
    cards = []
    for key in APPLICATION_STATUSES:
        if key == "not_applied":
            continue
        cards.append(
            f'<div class="stat"><span>{esc(labels[key])}</span>'
            f'<strong>{dashboard["by_status"][key]}</strong></div>'
        )

    rows = []
    for job in jobs:
        current = job["application_status"]
        options = "".join(
            f'<option value="{esc(value)}" {"selected" if value == current else ""}>'
            f'{esc(labels[value])}</option>' for value in APPLICATION_STATUSES
        )
        history = tracker.application_history(job["job_url"])
        history_html = "".join(
            f'<li><b>{esc(labels.get(event["status"], event["status"]))}</b> · '
            f'{esc(event["changed_at"][:16].replace("T", " "))}'
            f'{("<br>" + esc(event["notes"])) if event["notes"] else ""}</li>'
            for event in history
        ) or "<li>No status changes yet.</li>"
        rows.append(f"""
        <tr>
          <td><b>{esc(job["title"])}</b><small>{esc(job["company"])} · {esc(job["location"])}</small>
              <a href="{safe_link(job["job_url"])}" target="_blank" rel="noopener noreferrer">Open job ↗</a></td>
          <td><span class="pill">{esc(labels.get(current, current))}</span>
              <small>Match: {esc(job["match_status"])} · Score: {job["score"]}/100</small></td>
          <td>{esc(job.get("applied_at") or "—")}<small>Follow-up: {esc(job.get("follow_up_date") or "—")}</small></td>
          <td>
            <form method="post" action="/update" class="update-form">
              <input type="hidden" name="token" value="{esc(token)}">
              <input type="hidden" name="url" value="{esc(job["job_url"])}">
              <label>Status<select name="status">{options}</select></label>
              <div class="two"><label>Applied on<input type="date" name="applied_at" value="{esc(job.get("applied_at"))}"></label>
              <label>Follow-up<input type="date" name="follow_up_date" value="{esc(job.get("follow_up_date"))}"></label></div>
              <label>Applied via<input name="applied_via" value="{esc(job.get("applied_via"))}" placeholder="Company site / referral"></label>
              <label>Application ID<input name="application_id" value="{esc(job.get("application_id"))}" placeholder="Optional"></label>
              <label>Recruiter<input name="recruiter" value="{esc(job.get("recruiter"))}" placeholder="Optional"></label>
              <label>Resume version<input name="resume_version" value="{esc(job.get("resume_version"))}" placeholder="e.g. frontend-v3.pdf"></label>
              <label>Notes<textarea name="notes" rows="2">{esc(job.get("notes"))}</textarea></label>
              <button type="submit">Save update</button>
            </form>
            <details><summary>Application history ({len(history)})</summary><ul class="history">{history_html}</ul></details>
          </td>
        </tr>""")

    table = "".join(rows) or '<tr><td colspan="4" class="empty">No matching jobs. Run a scan or add a job below.</td></tr>'
    status_options = '<option value="all">All statuses</option>' + "".join(
        f'<option value="{key}" {"selected" if key == status else ""}>{esc(labels[key])}</option>'
        for key in APPLICATION_STATUSES
    )
    today = date.today().isoformat()
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="referrer" content="no-referrer"><title>My Job Tracker</title>
<style>
:root{{--bg:#f4f6fa;--panel:#fff;--ink:#182230;--muted:#657184;--line:#e3e8ef;--accent:#315eea}}
*{{box-sizing:border-box}}body{{margin:0;background:var(--bg);color:var(--ink);font:14px/1.5 system-ui,-apple-system,Segoe UI,sans-serif}}
header{{background:#111d35;color:white;padding:24px max(20px,calc((100vw - 1400px)/2))}}
header h1{{margin:0;font-size:24px}}header p{{margin:5px 0 0;color:#c8d2e5}}
main{{max-width:1400px;margin:24px auto;padding:0 20px}}.stats{{display:grid;grid-template-columns:repeat(6,minmax(110px,1fr));gap:12px;margin-bottom:18px}}
.stat,.panel{{background:var(--panel);border:1px solid var(--line);border-radius:12px;padding:16px}}
.stat span{{display:block;color:var(--muted);font-size:12px}}.stat strong{{font-size:27px}}
.toolbar{{display:flex;gap:10px;align-items:center;flex-wrap:wrap;margin:16px 0}}
input,select,textarea{{width:100%;padding:9px 10px;border:1px solid #cbd4e1;border-radius:7px;background:white;color:var(--ink);font:inherit}}
.toolbar input{{max-width:360px}}.toolbar select{{width:auto;min-width:160px}}
button,.button{{background:var(--accent);color:white;border:0;border-radius:7px;padding:10px 14px;font:600 13px system-ui;cursor:pointer;text-decoration:none;display:inline-block}}
button:hover,.button:hover{{filter:brightness(.93)}}.table-wrap{{overflow-x:auto;background:white;border:1px solid var(--line);border-radius:12px}}
table{{width:100%;border-collapse:collapse;min-width:1050px}}th,td{{padding:14px;text-align:left;vertical-align:top;border-bottom:1px solid var(--line)}}
th{{background:#f8f9fc;color:var(--muted);font-size:12px;text-transform:uppercase;letter-spacing:.04em}}
td:first-child{{min-width:190px}}td:nth-child(4){{width:330px}}small{{display:block;color:var(--muted);margin:4px 0}}td a{{color:var(--accent);font-size:12px}}
.pill{{display:inline-block;border-radius:20px;background:#edf1ff;color:#304fc0;padding:3px 9px;font-size:12px}}
.update-form{{display:grid;gap:8px}}label{{display:block;color:var(--muted);font-size:11px;font-weight:650}}label input,label select,label textarea{{margin-top:3px;font-size:12px}}
.two{{display:grid;grid-template-columns:1fr 1fr;gap:8px}}.history{{padding-left:18px;color:var(--muted);font-size:12px}}details{{margin-top:9px;color:var(--muted);font-size:12px}}
.empty{{text-align:center;padding:32px;color:var(--muted)}}.lower{{display:grid;grid-template-columns:1fr 1fr;gap:16px;margin-top:20px}}
.panel h2{{margin:0 0 12px;font-size:17px}}.add-form{{display:grid;grid-template-columns:1fr 1fr;gap:10px}}.add-form .wide{{grid-column:1/-1}}
.notice{{color:var(--muted);font-size:12px;margin:14px 0}}@media(max-width:850px){{.stats{{grid-template-columns:repeat(3,1fr)}}.lower{{grid-template-columns:1fr}}}}
@media(max-width:480px){{.stats{{grid-template-columns:repeat(2,1fr)}}main{{padding:0 12px}}header{{padding:20px}}.add-form{{grid-template-columns:1fr}}.add-form .wide{{grid-column:auto}}}}
</style></head><body>
<header><h1>My Job Tracker</h1><p>Private application pipeline · data stays in your local SQLite database</p></header>
<main>
<section class="stats">
<div class="stat"><span>Total applications</span><strong>{dashboard["total_applications"]}</strong></div>
{''.join(cards)}
<div class="stat"><span>Follow-ups due</span><strong>{dashboard["due_follow_ups"]}</strong></div>
</section>
<form class="toolbar" method="get" action="/">
<input type="search" name="q" value="{esc(search)}" placeholder="Search company, role, location or notes">
<select name="status">{status_options}</select><button type="submit">Filter</button>
<a class="button" href="/export">Export applications CSV</a><a class="button" href="/">Clear</a>
</form>
<div class="table-wrap"><table><thead><tr><th>Role</th><th>Pipeline status</th><th>Dates</th><th>Update application</th></tr></thead>
<tbody>{table}</tbody></table></div>
<div class="lower">
<section class="panel"><h2>Add a job manually</h2>
<form method="post" action="/add" class="add-form">
<input type="hidden" name="token" value="{esc(token)}">
<label>Company<input name="company" required maxlength="160"></label>
<label>Job title<input name="title" required maxlength="160"></label>
<label class="wide">Job URL<input type="url" name="url" required placeholder="https://careers.example.com/jobs/123"></label>
<label>Location<input name="location" placeholder="Noida / Remote"></label>
<label>Source<input name="source" value="manual"></label>
<div class="wide"><button type="submit">Add job</button></div>
</form></section>
<section class="panel"><h2>How to use this dashboard</h2>
<p>1. Run your job scan from the project folder to refresh discovered roles.</p>
<p>2. Open this page and update a role after you actually submit an application.</p>
<p>3. Set a follow-up date and review the due count each day.</p>
<p>4. Export the application list to open it in Excel.</p>
<p class="notice">This dashboard never submits applications or sends follow-up messages. Keep this page on your own computer and do not expose its port to the internet.</p>
</section></div>
</main></body></html>"""


def create_handler(tracker, token):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, fmt, *args):
            print("dashboard:", fmt % args)

        def _send(self, body, status=200, content_type="text/html; charset=utf-8", download_name=None):
            payload = body if isinstance(body, bytes) else body.encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(payload)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            if download_name:
                self.send_header("Content-Disposition", f'attachment; filename="{download_name}"')
            self.send_header("Content-Security-Policy", "default-src 'none'; style-src 'unsafe-inline'; form-action 'self'; base-uri 'none'; frame-ancestors 'none'")
            self.end_headers()
            self.wfile.write(payload)

        def do_GET(self):
            parsed = urlparse(self.path)
            if parsed.path == "/export":
                output = PROJECT_ROOT / "data" / "applications.csv"
                tracker.export_applications_csv(output)
                self._send(output.read_bytes(), content_type="text/csv; charset=utf-8", download_name="applications.csv")
                return
            if parsed.path != "/":
                self._send("Not found", 404)
                return
            query = parse_qs(parsed.query)
            search = query.get("q", [""])[0][:120]
            status = query.get("status", ["all"])[0]
            self._send(render_page(tracker, token, search, status))

        def do_POST(self):
            if self.headers.get("Host", "").split(":")[0] not in ("127.0.0.1", "localhost"):
                self._send("Forbidden", 403)
                return
            length = int(self.headers.get("Content-Length", "0"))
            if length < 0 or length > 20000:
                self._send("Request too large", 413)
                return
            form = parse_qs(self.rfile.read(length).decode("utf-8"), keep_blank_values=True)
            value = lambda key: form.get(key, [""])[0].strip()
            if not secrets.compare_digest(value("token"), token):
                self._send("Invalid session token. Reload the dashboard.", 403)
                return
            try:
                if self.path == "/add":
                    tracker.add_manual_job(value("company"), value("title"), value("url"),
                                           value("location"), value("source") or "manual")
                elif self.path == "/update":
                    status = value("status")
                    if status not in APPLICATION_STATUSES:
                        raise ValueError("Choose a valid application status.")
                    for field in ("applied_at", "follow_up_date"):
                        if value(field):
                            date.fromisoformat(value(field))
                    found = tracker.update_application(
                        value("url"), status,
                        applied_at=value("applied_at") or None,
                        follow_up_date=value("follow_up_date") or None,
                        notes=value("notes"),
                        applied_via=value("applied_via"),
                        application_id=value("application_id"),
                        recruiter=value("recruiter"),
                        resume_version=value("resume_version"),
                        clear_follow_up=not bool(value("follow_up_date")),
                    )
                    if not found:
                        raise ValueError("Job not found in the tracker. Refresh the page.")
                else:
                    self._send("Not found", 404)
                    return
            except (ValueError, UnicodeDecodeError) as error:
                self._send(f"<h2>Could not save</h2><p>{esc(error)}</p><a href='/'>Return to dashboard</a>", 400)
                return
            self.send_response(303)
            self.send_header("Location", "/")
            self.send_header("Cache-Control", "no-store")
            self.end_headers()

    return Handler


def main():
    parser = argparse.ArgumentParser(description="Run the private local job tracker dashboard.")
    parser.add_argument("--host", default="127.0.0.1", help="Loopback only; do not expose publicly.")
    parser.add_argument("--port", type=int, default=8765)
    args = parser.parse_args()
    if args.host not in ("127.0.0.1", "localhost"):
        raise SystemExit("Security: dashboard must bind to 127.0.0.1 or localhost only.")
    if not 1024 <= args.port <= 65535:
        raise SystemExit("Port must be between 1024 and 65535.")
    token = secrets.token_urlsafe(32)
    server = ThreadingHTTPServer((args.host, args.port), create_handler(JobTracker(), token))
    print(f"Job tracker dashboard: http://127.0.0.1:{args.port}")
    print("Local-only server. Press Ctrl+C to stop.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopping dashboard...")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
