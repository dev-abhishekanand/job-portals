import json
import os
import re
import subprocess
from datetime import datetime
from server import canonical_url, is_duplicate

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
QUEUE_PATH = os.path.join(BASE_DIR, "action_queue.json")
APPLIED_PATH = os.path.join(BASE_DIR, "applied_jobs.json")
FOLLOWUP_PATH = os.path.join(BASE_DIR, "followup_queue.json")

KEYWORDS = [
    "react",
    "frontend",
    "front-end",
    "front end",
    "next.js",
    "nextjs",
    "ui developer",
    "typescript",
    "javascript",
    "full stack",
    "fullstack",
    "mern",
]


def load_json(path):
    if not os.path.exists(path):
        return []
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def save_json(path, data):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)


def fetch_gmail_alerts():
    query = "newer_than:2d (from:jobalerts-noreply@linkedin.com OR from:naukri.com OR from:indeed.com)"
    try:
        res = subprocess.run(
            ["gmail", "readonly", "read", query, "--max", "8"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            timeout=45,
            shell=True,
        )
    except FileNotFoundError:
        print("Note: 'gmail' CLI is only available inside Antigravity's authenticated session.")
        return ""
    if res.returncode != 0:
        print(f"Gmail CLI returned code {res.returncode}: {res.stderr.strip()}")
        return ""
    return res.stdout


def extract_jobs(raw_text, all_existing):
    new_items = []
    if not raw_text:
        return new_items

    for m in re.finditer(r"https://www\.linkedin\.com/comm/jobs/view/(\d+)/", raw_text):
        url = canonical_url(f"https://www.linkedin.com/jobs/view/{m.group(1)}/")
        snippet = raw_text[max(0, m.start() - 250) : m.start()].splitlines()
        lines = [l.strip() for l in snippet if l.strip() and "http" not in l]
        title = lines[-3] if len(lines) >= 3 else (lines[-1] if lines else "Frontend / React Role")
        company = lines[-2] if len(lines) >= 2 else "LinkedIn Alert"
        location = lines[-1] if len(lines) >= 1 else "India"
        candidate = {
            "id": f"gmail-li-{m.group(1)}",
            "type": "apply",
            "portal": "Gmail • LinkedIn Alert",
            "title": title,
            "company": company,
            "location": location,
            "url": url,
            "pitch": "3.5+ yrs in React.js, Next.js & TypeScript (10K+ MAU SaaS apps). Immediate joiner (0 days notice).",
            "done": False,
        }
        if any(k in title.lower() for k in KEYWORDS) and not is_duplicate(candidate, all_existing + new_items):
            new_items.append(candidate)

    for m in re.finditer(r"https://in\.indeed\.com/rc/clk/dl\?jk=([a-zA-Z0-9]+)", raw_text):
        url = canonical_url(f"https://in.indeed.com/viewjob?jk={m.group(1)}")
        snippet = raw_text[max(0, m.start() - 320) : m.start()].splitlines()
        lines = [l.strip() for l in snippet if l.strip() and "http" not in l]
        title = next((l for l in lines if any(k in l.lower() for k in KEYWORDS)), "")
        if title:
            candidate = {
                "id": f"gmail-ind-{m.group(1)}",
                "type": "apply",
                "portal": "Gmail • Indeed Alert",
                "title": title,
                "company": lines[1] if len(lines) > 1 else "Indeed Alert",
                "location": "India",
                "url": url,
                "pitch": "3.5+ yrs in React.js, Next.js & TypeScript. Immediate joiner (0 days notice).",
                "done": False,
            }
            if not is_duplicate(candidate, all_existing + new_items):
                new_items.append(candidate)

    return new_items


def main():
    print(f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] Checking Gmail job alerts...")
    queue = load_json(QUEUE_PATH)
    applied = load_json(APPLIED_PATH)
    followups = load_json(FOLLOWUP_PATH)
    closed = load_json(os.path.join(BASE_DIR, "closed_jobs.json"))
    all_existing = queue + applied + followups + closed

    raw = fetch_gmail_alerts()
    new_jobs = extract_jobs(raw, all_existing)
    if new_jobs:
        queue.extend(new_jobs)
        save_json(QUEUE_PATH, queue)
        print(f"Added {len(new_jobs)} new matching job(s) to action_queue.json.")
        subprocess.run(["git", "add", "action_queue.json"], cwd=BASE_DIR, check=False)
        subprocess.run(
            ["git", "commit", "-m", f"Auto-sync {len(new_jobs)} Gmail job alert(s)"],
            cwd=BASE_DIR,
            check=False,
        )
        subprocess.run(["git", "push", "origin", "master"], cwd=BASE_DIR, check=False)
    else:
        print("No new matching Gmail jobs found (all duplicates/applied filtered out).")


if __name__ == "__main__":
    main()
