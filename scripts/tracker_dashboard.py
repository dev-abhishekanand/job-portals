"""Private, local-only browser dashboard for the job application tracker."""

import argparse
import html
import secrets
import subprocess
import sys
import json
from datetime import date, datetime, timezone
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlencode, urlparse, urlsplit

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from tracking.store import APPLICATION_STATUSES, JobTracker
from tracking.reports import build_weekly_report, render_markdown
from tracking.scan_health import evaluate_scan_health, format_health_line
from matching.shortlist import build_daily_shortlist
from matching.region import is_job_in_region
from scripts.scan_monitor import read_scan_log_tail, read_scan_status, scan_is_active
from gmail_integration.store import GmailStore
from gmail_integration.service import gmail_is_connected, sync_gmail


def esc(value):
    return html.escape(str(value or ""), quote=True)


def safe_link(value):
    try:
        parsed = urlsplit(str(value or ""))
        return esc(value) if parsed.scheme.lower() in ("http", "https") and parsed.netloc else "#"
    except ValueError:
        return "#"


def load_matching_profile():
    """Load private matching preferences when configured; never expose them."""
    profile_path = PROJECT_ROOT / "config" / "profile.json"
    try:
        with profile_path.open("r", encoding="utf-8") as file:
            profile = json.load(file)
        return profile if isinstance(profile, dict) else {}
    except (OSError, ValueError):
        return {}



def render_gmail_panel(tracker, token):
    store = GmailStore(tracker.db_path)
    counts = store.counts()
    connected = gmail_is_connected()
    last_sync = store.get_state("last_sync_at", "Never") or "Never"
    pending = store.list_messages("pending", 50)
    cards = []
    for item in pending:
        proposed = item.get("proposed_status")
        matched = bool(item.get("matched_job_url"))
        approve = ""
        if proposed in APPLICATION_STATUSES and matched:
            approve = f"""<form method="post" action="/gmail-approve"><input type="hidden" name="token" value="{esc(token)}"><input type="hidden" name="message_id" value="{esc(item['message_id'])}"><button type="submit">Approve status: {esc(proposed.title())}</button></form>"""
        elif proposed:
            approve = "<small>Suggested status needs a manual job match before approval.</small>"
        matched_label = (item.get("matched_company", "") + " — " + item.get("matched_title", "")).strip(" —") if matched else "No confident job match"
        cards.append(f"""<article class="gmail-card"><b>{esc(item.get('subject') or '(No subject)')}</b><small>{esc(item.get('sender'))} · {esc(item.get('received_at'))}</small><p>{esc(item.get('snippet'))}</p><small>Type: {esc(item.get('category', 'other').replace('_', ' ').title())} · Confidence: {esc(item.get('confidence', 'low'))} · Suggested status: {esc(proposed or 'None')}</small><small>Matched job: {esc(matched_label)}</small><div class="gmail-actions"><a href="{safe_link(item.get('gmail_url'))}" target="_blank" rel="noopener noreferrer">Open email ↗</a>{approve}<form method="post" action="/gmail-ignore"><input type="hidden" name="token" value="{esc(token)}"><input type="hidden" name="message_id" value="{esc(item['message_id'])}"><button type="submit" class="secondary">Ignore</button></form></div></article>""")
    if connected:
        action = f"""<form method="post" action="/gmail-sync"><input type="hidden" name="token" value="{esc(token)}"><button type="submit">Sync Gmail now</button></form>"""
        note = "Connected locally. Automatic sync runs every 12 hours while this dashboard is open."
    else:
        action = f"""<form method="post" action="/gmail-connect"><input type="hidden" name="token" value="{esc(token)}"><button type="submit">Connect Gmail (read-only)</button></form>"""
        note = "Place your Google Desktop OAuth JSON at config/gmail_credentials.json, then connect."
    empty = '<p class="notice">No pending Gmail items. Connect Gmail and sync to review job-related messages.</p>'
    return f"""<section class="panel gmail-panel"><h2>Gmail job-email review</h2><p class="notice">Pending: {counts['pending']} · Approved: {counts['approved']} · Ignored: {counts['ignored']} · Last sync: {esc(last_sync)}</p><p>{esc(note)}</p>{action}<div class="gmail-grid">{''.join(cards) or empty}</div><p class="notice">Nothing changes automatically. Approving a matched suggestion updates the tracker; Gmail messages are never modified.</p></section>"""

def render_page(tracker, token, search="", status="not_applied", match="all", page_number=1):
    dashboard = tracker.application_dashboard()
    profile = load_matching_profile()
    country = profile.get("country") or "India"
    # Keep the India-first promise even for rows saved by older scanner
    # versions before the region gate existed.
    all_jobs = [
        job for job in tracker.list_jobs(limit=5000)
        if is_job_in_region(job, country=country)
    ]
    jobs = all_jobs
    recent_scans = tracker.recent_scan_runs(5)
    scan_health = evaluate_scan_health(
        tracker.recent_scan_runs(10),
        failures=tracker.recent_scan_failures(50),
    )
    weekly_report = build_weekly_report(tracker)
    outreach_due = tracker.due_outreach(days=7)
    follow_ups = tracker.upcoming_follow_ups(14)
    applied_jobs = tracker.list_applications(limit=100)
    new_matches = {
        key: [
            job for job in items
            if is_job_in_region(job, country=country)
        ]
        for key, items in tracker.new_matches(1).items()
    }
    scan_status = read_scan_status()
    scan_log = read_scan_log_tail()
    scan_running = scan_is_active(scan_status)
    gmail_panel = render_gmail_panel(tracker, token)
    strong_count = sum(1 for job in all_jobs if job["match_status"] == "strong")
    potential_count = sum(1 for job in all_jobs if job["match_status"] == "potential")
    if status != "all" and status not in APPLICATION_STATUSES:
        status = "all"
    if status != "all":
        jobs = [job for job in jobs if job["application_status"] == status]
    if match not in ("all", "strong", "potential", "rejected"):
        match = "all"
    if match != "all":
        jobs = [job for job in jobs if job["match_status"] == match]
    needle = search.casefold().strip()
    if needle:
        jobs = [
            job for job in jobs
            if needle in " ".join(str(job.get(key) or "") for key in
                                  ("company", "title", "location", "notes")).casefold()
        ]

    daily_shortlist = build_daily_shortlist(jobs, profile, limit=10)

    # Render a small page at a time. The full filtered set remains searchable,
    # but application history is fetched only for the visible rows.
    page_size = 50
    total_filtered = len(jobs)
    total_pages = max(1, (total_filtered + page_size - 1) // page_size)
    try:
        page_number = int(page_number)
    except (TypeError, ValueError):
        page_number = 1
    page_number = max(1, min(page_number, total_pages))
    start_index = (page_number - 1) * page_size
    jobs = jobs[start_index:start_index + page_size]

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

    histories_by_identity = tracker.application_histories(
        [job["identity_key"] for job in jobs]
    )
    rows = []
    for job in jobs:
        current = job["application_status"]
        options = "".join(
            f'<option value="{esc(value)}" {"selected" if value == current else ""}>'
            f'{esc(labels[value])}</option>' for value in APPLICATION_STATUSES
        )
        history = histories_by_identity.get(job["identity_key"], [])
        try:
            matched_skills = json.loads(job.get("matched_skills") or "[]")
            match_reasons = json.loads(job.get("match_reasons") or "[]")
            rejection_reasons = json.loads(job.get("rejection_reasons") or "[]")
        except (TypeError, ValueError):
            matched_skills, match_reasons, rejection_reasons = [], [], []
        description = str(job.get("description") or "").strip()
        description_preview = description[:900] + ("…" if len(description) > 900 else "")
        match_detail = " · ".join(str(item) for item in match_reasons)
        rejection_detail = " · ".join(str(item) for item in rejection_reasons)
        history_html = "".join(
            f'<li><b>{esc(labels.get(event["status"], event["status"]))}</b> · '
            f'{esc(event["changed_at"][:16].replace("T", " "))}'
            f'<small>Applied: {esc(event.get("applied_at") or "—")} · Follow-up: {esc(event.get("follow_up_date") or "—")}</small>'
            f'<small>Via: {esc(event.get("applied_via") or "—")} · Application ID: {esc(event.get("application_id") or "—")}</small>'
            f'<small>Recruiter: {esc(event.get("recruiter") or "—")} · Resume: {esc(event.get("resume_version") or "—")}</small>'
            f'{("<p>" + esc(event["notes"]) + "</p>") if event["notes"] else ""}</li>'
            for event in history
        ) or "<li>No status changes yet.</li>"
        rows.append(f"""
        <tr>
          <td><b>{esc(job["title"])}</b><small>{esc(job["company"])} · {esc(job["location"])}</small>
              <small>{esc(job.get("workplace_type") or "Work mode not specified")} · {esc(job.get("employment_type") or "Employment type not specified")}</small>
              <a href="{safe_link(job["job_url"])}" target="_blank" rel="noopener noreferrer">Open job ↗</a>
              <form method="post" action="/prepare" class="inline-action"><input type="hidden" name="token" value="{esc(token)}"><input type="hidden" name="url" value="{esc(job["job_url"])}"><button type="submit" class="secondary">Prepare application ↗</button></form>
              <details><summary>Why this job matched / what to check</summary>
                <p><b>Matched skills:</b> {esc(", ".join(matched_skills) or "Not specified")}</p>
                <p><b>Match notes:</b> {esc(match_detail or "No match explanation stored")}</p>
                <p><b>Eligibility warnings:</b> {esc(rejection_detail or "No rejection reasons")}</p>
                <p><b>Experience:</b> {esc(job.get("min_experience") if job.get("min_experience") is not None else "Not stated")} – {esc(job.get("max_experience") if job.get("max_experience") is not None else "Not stated")} years</p>
                <p><b>Description preview:</b><br>{esc(description_preview or "No description stored")}</p>
              </details></td>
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
    query_params = {"q": search, "status": status, "match": match}
    previous_link = ""
    next_link = ""
    if page_number > 1:
        previous_link = (
            f'<a class="button secondary" href="/?{urlencode({**query_params, "page": page_number - 1})}">← Previous</a>'
        )
    if page_number < total_pages:
        next_link = (
            f'<a class="button" href="/?{urlencode({**query_params, "page": page_number + 1})}">Next →</a>'
        )
    pagination = (
        f'<nav class="pagination"><span>Showing {start_index + 1 if total_filtered else 0}–'
        f'{min(start_index + page_size, total_filtered)} of {total_filtered} jobs · '
        f'Page {page_number} of {total_pages}</span>{previous_link}{next_link}</nav>'
    )
    status_options = '<option value="all">All application statuses</option>' + "".join(
        f'<option value="{key}" {"selected" if key == status else ""}>{esc(labels[key])}</option>'
        for key in APPLICATION_STATUSES
    )
    match_labels = {"all": "All match types", "strong": "Strong matches", "potential": "Potential matches", "rejected": "Rejected"}
    match_options = "".join(
        f'<option value="{key}" {"selected" if key == match else ""}>{label}</option>'
        for key, label in match_labels.items()
    )
    shortlist_cards = "".join(
        f'<article class="shortlist-card">'
        f'<div class="priority">Priority {item["priority_score"]}/100</div>'
        f'<h3>{esc(item["job"].get("title") or "Untitled role")}</h3>'
        f'<small>{esc(item["job"].get("company") or "Company not listed")} · '
        f'{esc(item["job"].get("location") or "Location not specified")}</small>'
        f'<small>Match score: {item["match_score"]}/100 · '
        f'{esc(item["job"].get("match_status", "potential").title())}</small>'
        f'<ul>{"".join(f"<li>{esc(reason)}</li>" for reason in item["reasons"][:4])}</ul>'
        f'<div class="shortlist-actions">'
        f'<a href="{safe_link(item["job"].get("job_url"))}" target="_blank" rel="noopener noreferrer">Review job ↗</a>'
        f'<form method="post" action="/prepare"><input type="hidden" name="token" value="{esc(token)}">'
        f'<input type="hidden" name="url" value="{esc(item["job"].get("job_url"))}">'
        f'<button type="submit" class="secondary">Prepare application</button></form></div></article>'
        for item in daily_shortlist
    ) or '<p class="notice">No un-applied strong or potential matches yet. Run the scanner or add jobs manually.</p>'

    health_state = str(scan_health.get("state") or "idle")
    health_banner = (
        f'<section class="health-banner health-{esc(health_state)}">'
        f'<div><b>Scan health: {esc(health_state.title())}</b>'
        f'<p>{esc(scan_health.get("message") or "")}</p></div>'
        f'<small>{esc(scan_health.get("recommendation") or "")}</small></section>'
    )

    failing_rows = "".join(
        f'<li><b>{esc(item["company"])}</b> · {item["count"]} failure(s)'
        f'<small>{esc(item.get("last_error") or "No error detail")}</small></li>'
        for item in (scan_health.get("top_failing_companies") or [])[:5]
    ) or '<li>No company fetch failures recorded.</li>'
    last_good_label = (
        f'{scan_health["age_hours"]:g}h ago'
        if scan_health.get("age_hours") is not None else "Never"
    )
    scan_health_panel = f"""
<section class="panel scan-health-panel">
<h2>Scan health</h2>
<p class="notice">{esc(format_health_line(scan_health))}</p>
<div class="mini-stats">
  <div><span>Usable runs</span><b>{scan_health.get("good_runs", 0)}/{scan_health.get("total_runs", 0)}</b></div>
  <div><span>Success rate</span><b>{scan_health.get("success_rate", 0):.0%}</b></div>
  <div><span>Empty in a row</span><b>{scan_health.get("consecutive_empty_runs", 0)}</b></div>
  <div><span>Last good scan</span><b>{esc(last_good_label)}</b></div>
</div>
<ul class="failing-list">{failing_rows}</ul>
<p class="notice">Unhealthy scans also append to <code>logs/scan_alerts.log</code>. Run <code>python scripts\\check_scan_health.py</code> from Task Scheduler for an external check.</p>
</section>
"""

    outreach_rows = "".join(
        f'<tr><td><b>{esc(item.get("company"))}</b><small>{esc(item.get("title"))}</small>'
        f'<small>{esc(item.get("job_url"))}</small></td>'
        f'<td>{esc(item.get("contact_name") or "Unnamed contact")}'
        f'<small>{esc(item.get("contact_role") or "Role unknown")} · {esc(item.get("channel"))}</small></td>'
        f'<td><span class="pill">{esc(str(item.get("stage") or "").replace("_", " ").title())}</span></td>'
        f'<td>{esc(item.get("next_follow_up") or "—")}</td>'
        f'<td><form method="post" action="/outreach-sent">'
        f'<input type="hidden" name="token" value="{esc(token)}">'
        f'<input type="hidden" name="outreach_id" value="{esc(item.get("outreach_id"))}">'
        f'<button type="submit" class="secondary">Mark sent</button></form></td></tr>'
        for item in outreach_due
    )
    outreach_panel = f"""
<section class="panel outreach-panel">
<h2>Outreach &amp; referral cadence</h2>
<p class="notice">Active threads due in the next 7 days: <b>{len(outreach_due)}</b>. Generate messages with <code>python scripts\\outreach.py --url &lt;job-url&gt; --save</code>. The dashboard never sends anything.</p>
<div class="table-wrap"><table><thead><tr><th>Role</th><th>Contact</th><th>Next stage</th><th>Due</th><th>Action</th></tr></thead>
<tbody>{outreach_rows or '<tr><td colspan="5" class="empty">No outreach due. Create a referral thread from the command line, then it appears here.</td></tr>'}</tbody></table></div>
</section>
"""

    def _pct(value):
        return "n/a" if value is None else f"{value:.0%}"

    recommendation_items = "".join(
        f"<li>{esc(item)}</li>"
        for item in weekly_report.get("recommendations", [])
    )
    weekly_panel = f"""
<section class="panel weekly-panel">
<h2>This week's funnel</h2>
<p class="notice">{esc(weekly_report["window"]["start"])} to {esc(weekly_report["window"]["end"])} · decision summary, not a guarantee of outcomes.</p>
<div class="mini-stats">
  <div><span>Applications</span><b>{weekly_report["applications"]}</b></div>
  <div><span>Responses</span><b>{weekly_report["responses_received"]}</b></div>
  <div><span>Interviews</span><b>{weekly_report["interviews"]}</b></div>
  <div><span>Offers</span><b>{weekly_report["offers"]}</b></div>
  <div><span>Response rate</span><b>{_pct(weekly_report["response_rate"])}</b></div>
  <div><span>Outreach sent</span><b>{weekly_report["outreach_sent"]}</b></div>
  <div><span>Follow-ups due</span><b>{weekly_report["follow_ups_due"]}</b></div>
</div>
<h3>Recommended next actions</h3>
<ul class="recommendations">{recommendation_items}</ul>
<a class="button" href="/weekly-report">Download Markdown report</a>
</section>
"""
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="referrer" content="no-referrer">{'<meta http-equiv="refresh" content="8">' if scan_running else ''}<title>My Job Tracker</title>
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
.empty{{text-align:center;padding:32px;color:var(--muted)}}.pagination{{display:flex;align-items:center;justify-content:flex-end;gap:10px;flex-wrap:wrap;padding:14px;background:white;border:1px solid var(--line);border-top:0;color:var(--muted);font-size:12px}}.lower{{display:grid;grid-template-columns:1fr 1fr;gap:16px;margin-top:20px}}
.panel h2{{margin:0 0 12px;font-size:17px}}.add-form{{display:grid;grid-template-columns:1fr 1fr;gap:10px}}.add-form .wide{{grid-column:1/-1}}
.notice{{color:var(--muted);font-size:12px;margin:14px 0}}
.health-banner{{display:flex;align-items:flex-start;justify-content:space-between;gap:16px;flex-wrap:wrap;margin:18px 0;padding:16px 18px;border-radius:12px;border:1px solid var(--line);background:#fff}}
.health-banner b{{font-size:16px}}.health-banner p{{margin:4px 0 0;color:var(--muted);font-size:13px}}.health-banner small{{color:var(--muted);max-width:520px;font-size:12px}}
.health-healthy{{background:#eaf8ef;border-color:#addcbe}}.health-degraded{{background:#fff7e6;border-color:#f0cf8a}}.health-stale,.health-failing{{background:#fdecec;border-color:#efb1b1}}.health-idle{{background:#f4f6fa}}
.mini-stats{{display:grid;grid-template-columns:repeat(auto-fit,minmax(120px,1fr));gap:10px;margin:12px 0}}
.mini-stats div{{border:1px solid var(--line);border-radius:9px;padding:10px;background:#fafbfe}}
.mini-stats span{{display:block;color:var(--muted);font-size:11px;text-transform:uppercase;letter-spacing:.03em}}.mini-stats b{{font-size:20px}}
.failing-list,.recommendations{{padding-left:18px;color:var(--muted);font-size:12px;margin:10px 0}}.failing-list li,.recommendations li{{margin:6px 0}}
.weekly-panel h3{{font-size:14px;margin:14px 0 4px}}
.scan-panel{{display:flex;align-items:center;justify-content:space-between;gap:16px;flex-wrap:wrap;background:#eaf0ff;border:1px solid #cdd9ff;border-radius:12px;padding:18px;margin:18px 0}}
.scan-panel h2{{margin:0;font-size:17px}}.scan-panel button:disabled{{opacity:.55;cursor:not-allowed}}.scan-output{{margin:-6px 0 18px}}.scan-output pre{{white-space:pre-wrap;overflow-wrap:anywhere;max-height:260px;overflow:auto;background:#101827;color:#e5edf8;padding:12px;border-radius:8px;font-size:12px}}.scan-panel p{{margin:4px 0 0;color:var(--muted);font-size:12px}}
.shortlist-grid{{display:grid;grid-template-columns:repeat(auto-fit,minmax(260px,1fr));gap:12px}}
.shortlist-card{{border:1px solid var(--line);border-radius:10px;padding:13px;background:#fff}}
.shortlist-card h3{{font-size:14px;margin:0 0 3px}}.shortlist-card .priority{{font-weight:750;color:#2447b8}}
.shortlist-card ul{{padding-left:18px;margin:8px 0;color:var(--muted);font-size:12px}}
.shortlist-card .shortlist-actions{{display:flex;gap:12px;align-items:center;flex-wrap:wrap}}
.secondary{{background:#475569}}.inline-action{{margin-top:8px}}.inline-action button{{padding:7px 9px;font-size:11px}}.gmail-panel{{margin:18px 0}}.gmail-grid{{display:grid;grid-template-columns:repeat(auto-fit,minmax(260px,1fr));gap:10px;margin-top:14px}}.gmail-card{{border:1px solid var(--line);border-radius:9px;padding:12px;background:#fff;min-width:0}}.gmail-card p{{overflow-wrap:anywhere}}.gmail-actions{{display:flex;gap:8px;align-items:center;flex-wrap:wrap;margin-top:10px}}.gmail-actions button{{padding:7px 9px;font-size:11px}}@media(max-width:850px){{.stats{{grid-template-columns:repeat(3,1fr)}}.lower{{grid-template-columns:1fr}}}}
@media(max-width:480px){{.stats{{grid-template-columns:repeat(2,1fr)}}main{{padding:0 12px}}header{{padding:20px}}.add-form{{grid-template-columns:1fr}}.add-form .wide{{grid-column:auto}}}}
</style></head><body>
<header><h1>My Job Tracker</h1><p>Private application pipeline · data stays in your local SQLite database</p></header>
<main>
{health_banner}
<section class="stats">
<div class="stat"><span>Saved vacancies</span><strong>{len(all_jobs)}</strong></div>
<div class="stat"><span>Strong matches</span><strong>{strong_count}</strong></div>
<div class="stat"><span>Potential matches</span><strong>{potential_count}</strong></div>
<div class="stat"><span>Total applications</span><strong>{dashboard["total_applications"]}</strong></div>
{''.join(cards)}
<div class="stat"><span>Follow-ups due</span><strong>{dashboard["due_follow_ups"]}</strong></div>
</section>
<section class="scan-panel">
  <div><h2>Daily job discovery</h2><p>Scanner status: <b>{esc(scan_status.get("state", "idle").replace("_", " ").title())}</b> · {esc(scan_status.get("updated_at") or "No scan started yet")}</p>
  <p>{esc(scan_status.get("message") or "Start a scan to refresh your job matches.")}</p></div>
  <form method="post" action="/scan"><input type="hidden" name="token" value="{esc(token)}"><button type="submit" {"disabled" if scan_running else ""}>{"Scan already running" if scan_running else "Run job scanner in Command Prompt"}</button></form>
  <a class="button secondary" href="https://github.com/dev-abhishekanand/my-job-discovery/actions" target="_blank" rel="noopener noreferrer">GitHub Actions ↗</a>
</section>
<section class="panel scan-output"><h2>Latest scan output</h2><pre>{esc(scan_log or "No scanner output yet.")}</pre></section>
{scan_health_panel}
{weekly_panel}
{gmail_panel}
<section class="panel daily-shortlist">
<h2>Today's priority shortlist</h2>
<p class="notice">Top {len(daily_shortlist)} un-applied strong / potential matches. Only jobs with a verified source posting date from today through the last 7 days are shown; older, future-dated or undated jobs are excluded. Priority is a review aid, not an eligibility guarantee.</p>
<div class="shortlist-grid">{shortlist_cards}</div>
</section>
<h2>Jobs to review and apply</h2>
<p class="notice">Only jobs marked Not applied are shown by default. Change the status filter to view another stage or all saved jobs.</p>
<form class="toolbar" method="get" action="/">
<input type="search" name="q" value="{esc(search)}" placeholder="Search company, role, location or notes">
<select name="status">{status_options}</select><select name="match">{match_options}</select><button type="submit">Filter</button>
<a class="button" href="/export">Export applications CSV</a><a class="button" href="/">Clear</a>
</form>
<div class="table-wrap"><table><thead><tr><th>Role</th><th>Pipeline status</th><th>Dates</th><th>Update application</th></tr></thead>
<tbody>{table}</tbody></table></div>
{pagination}
<section class="panel applied-pipeline">
<h2>Applied applications ({dashboard["total_applications"]})</h2>
<p class="notice">These jobs are kept here after you mark them as applied, so they no longer clutter the jobs-to-apply list. Use the follow-up date to track the next action. Showing the latest {len(applied_jobs)} applications (up to 100).</p>
<div class="table-wrap"><table><thead><tr><th>Role</th><th>Status</th><th>Applied on</th><th>Follow-up</th><th>Application details</th></tr></thead><tbody>
{"".join(
    f'<tr><td><b>{esc(job.get("title") or "Untitled role")}</b><small>{esc(job.get("company") or "Company not listed")} · {esc(job.get("location") or "Location not specified")}</small><a href="{safe_link(job.get("job_url"))}" target="_blank" rel="noopener noreferrer">Open job ↗</a></td>'
    f'<td><span class="pill">{esc(labels.get(job.get("application_status"), job.get("application_status") or "Applied"))}</span></td>'
    f'<td>{esc(job.get("applied_at") or "—")}</td><td>{esc(job.get("follow_up_date") or "Not scheduled")}</td>'
    f'<td><small>Via: {esc(job.get("applied_via") or "—")}</small><small>Application ID: {esc(job.get("application_id") or "—")}</small><small>Recruiter: {esc(job.get("recruiter") or "—")}</small><small>Notes: {esc(job.get("notes") or "—")}</small></td></tr>'
    for job in applied_jobs
) or '<tr><td colspan="5" class="empty">No applications recorded yet. After submitting a job, change its status to Applied in the jobs list.</td></tr>'}
</tbody></table></div>
</section>
{outreach_panel}
<div class="lower">
<section class="panel"><h2>Follow-ups due / coming up (14 days)</h2>
{''.join(f'<p><b>{esc(item["company"])} — {esc(item["title"])}</b><small>{esc(item.get("follow_up_date") or "")} · {esc(item.get("application_status") or "")}</small><a href="{safe_link(item["job_url"])}" target="_blank" rel="noopener noreferrer">Open job ↗</a></p>' for item in follow_ups) or '<p class="notice">No follow-ups due in the next 14 days.</p>'}
</section>
<section class="panel"><h2>Latest discovery runs</h2>
{''.join(f'<p><b>{esc(run["scan_status"].title())}</b> · {esc(run["completed_at"][:16].replace("T", " "))}<small>{run["companies_scanned"]} companies · {run["fetched_jobs"]} fetched · {run["new_jobs"]} new · {run["fetch_failures"]} failures</small></p>' for run in recent_scans) or '<p class="notice">No scan history yet. Click Run job scanner above.</p>'}
<p class="notice">New shortlisted roles in the last 24 hours: {len(new_matches["strong"])} strong, {len(new_matches["potential"])} potential.</p>
</section>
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
<section class="panel"><h2>Daily checklist &amp; application setup</h2>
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
            if parsed.path == "/weekly-report":
                report = build_weekly_report(tracker)
                markdown = render_markdown(report)
                self._send(
                    markdown,
                    content_type="text/markdown; charset=utf-8",
                    download_name=f"weekly-{report['window']['end']}.md",
                )
                return
            if parsed.path != "/":
                self._send("Not found", 404)
                return
            query = parse_qs(parsed.query)
            search = query.get("q", [""])[0][:120]
            status = query.get("status", ["not_applied"])[0]
            match = query.get("match", ["all"])[0]
            try:
                page_number = int(query.get("page", ["1"])[0])
            except ValueError:
                page_number = 1
            self._send(render_page(tracker, token, search, status, match, page_number))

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
                if self.path == "/scan":
                    if sys.platform != "win32":
                        raise RuntimeError("The one-click Command Prompt scanner launcher is currently supported on Windows.")
                    if scan_is_active(read_scan_status()):
                        raise RuntimeError("A job scan is already running. Wait for it to finish.")
                    command = "call " + subprocess.list2cmdline([
                        sys.executable, str(PROJECT_ROOT / "scripts" / "run_dashboard_scan.py")
                    ])
                    subprocess.Popen(
                        ["cmd.exe", "/k", command],
                        cwd=str(PROJECT_ROOT),
                        creationflags=subprocess.CREATE_NEW_CONSOLE,
                    )
                elif self.path == "/prepare":
                    if sys.platform != "win32":
                        raise RuntimeError("The application preparation launcher is currently supported on Windows.")
                    requested_url = value("url")
                    saved = next((job for job in tracker.list_jobs(limit=5000)
                                  if job.get("job_url") == requested_url), None)
                    if not saved:
                        raise ValueError("This job is not in the local tracker. Refresh the dashboard.")
                    if not (PROJECT_ROOT / "config" / "applicant.json").is_file():
                        raise FileNotFoundError("config/applicant.json is missing. Set up your private applicant profile first; see docs/APPLICATION_ASSISTANT.md.")
                    subprocess.Popen(
                        [
                            sys.executable,
                            str(PROJECT_ROOT / "scripts" / "prepare_application.py"),
                            "--url",
                            requested_url,
                        ],
                        cwd=str(PROJECT_ROOT),
                        creationflags=subprocess.CREATE_NEW_CONSOLE,
                    )
                elif self.path == "/gmail-connect":
                    credentials = PROJECT_ROOT / "config" / "gmail_credentials.json"
                    if not credentials.is_file():
                        raise FileNotFoundError("Place your Google Desktop OAuth JSON at config/gmail_credentials.json first. See docs/GMAIL_INTEGRATION.md.")
                    subprocess.Popen(
                        [sys.executable, str(PROJECT_ROOT / "scripts" / "gmail_auth.py")],
                        cwd=str(PROJECT_ROOT), creationflags=subprocess.CREATE_NEW_CONSOLE,
                    )
                elif self.path == "/gmail-sync":
                    if not gmail_is_connected():
                        raise RuntimeError("Connect Gmail first using the read-only OAuth setup.")
                    threading.Thread(target=_run_gmail_sync, args=(tracker,), daemon=True, name="gmail-manual-sync").start()
                elif self.path == "/gmail-ignore":
                    if not GmailStore(tracker.db_path).set_review_status(value("message_id"), "ignored"):
                        raise ValueError("This Gmail item is no longer pending review.")
                elif self.path == "/outreach-sent":
                    tracker.record_outreach_sent(
                        value("outreach_id"),
                        message="",
                    )
                elif self.path == "/gmail-approve":
                    gmail_store = GmailStore(tracker.db_path)
                    message_id = value("message_id")
                    item = next((row for row in gmail_store.list_messages("pending", 500) if row["message_id"] == message_id), None)
                    if not item:
                        raise ValueError("This Gmail item is no longer pending review.")
                    proposed = item.get("proposed_status")
                    if proposed not in APPLICATION_STATUSES or not item.get("matched_job_url"):
                        raise ValueError("This email has no confident job/status match. Update the tracker manually.")
                    if not tracker.update_application(
                        item["matched_job_url"], proposed,
                        notes="Approved from Gmail: " + (item.get("subject") or "Job email"),
                        applied_via="Gmail email review",
                    ):
                        raise ValueError("The matched job is no longer in the tracker.")
                    if not gmail_store.set_review_status(message_id, "approved"):
                        raise ValueError("The application status was updated, but the email review state changed concurrently. Refresh and verify the tracker.")
                elif self.path == "/add":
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
            except (ValueError, UnicodeDecodeError, RuntimeError, OSError, FileNotFoundError) as error:
                self._send(f"<h2>Could not save</h2><p>{esc(error)}</p><a href='/'>Return to dashboard</a>", 400)
                return
            self.send_response(303)
            self.send_header("Location", "/")
            self.send_header("Cache-Control", "no-store")
            self.end_headers()

    return Handler



_gmail_sync_lock = threading.Lock()


def _run_gmail_sync(tracker):
    if not _gmail_sync_lock.acquire(blocking=False):
        print("Gmail sync is already running; ignoring duplicate request.")
        return
    try:
        result = sync_gmail(tracker, GmailStore(tracker.db_path), initial_days=90)
        print("Gmail manual sync:", result)
    except Exception as error:
        print("Gmail manual sync failed:", error)
    finally:
        _gmail_sync_lock.release()

def _gmail_auto_sync_loop(tracker):
    store = GmailStore(tracker.db_path)
    while True:
        try:
            if gmail_is_connected() and _gmail_sync_lock.acquire(blocking=False):
                try:
                    last_sync = store.get_state("last_sync_epoch", "")
                    due = not last_sync or (datetime.now(timezone.utc).timestamp() - int(last_sync)) >= 12 * 60 * 60
                    if due:
                        result = sync_gmail(tracker, store, initial_days=90)
                        print("Gmail background sync:", result)
                finally:
                    _gmail_sync_lock.release()
        except Exception as error:
            print("Gmail background sync failed:", error)
        time.sleep(300)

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
    tracker = JobTracker()
    server = ThreadingHTTPServer((args.host, args.port), create_handler(tracker, token))
    threading.Thread(target=_gmail_auto_sync_loop, args=(tracker,), daemon=True, name="gmail-auto-sync").start()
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
