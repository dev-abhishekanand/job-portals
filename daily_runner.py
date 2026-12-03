import json
import os
import subprocess
import tempfile
import time
from datetime import datetime
from scrape_portals import run_scrape

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
STATE_PATH = os.path.join(BASE_DIR, "last_run_state.json")
QUEUE_PATH = os.path.join(BASE_DIR, "action_queue.json")

SCHEDULE_SLOTS = [
    {"id": "gmail_0800", "time": "08:00", "kind": "gmail", "label": "Morning Gmail Sync & Portal Scrape"},
    {"id": "naukri_0830", "time": "08:30", "kind": "portal", "label": "Wave 1: Naukri (30) + LinkedIn + Hirist + Cutshort"},
    {"id": "gmail_1400", "time": "14:00", "kind": "gmail", "label": "Midday Gmail Sync, Portal Scrape & Outreach Drafts"},
    {"id": "naukri_1400", "time": "14:00", "kind": "portal", "label": "Wave 2: Naukri (10) + Direct Outreach"},
    {"id": "gmail_2000", "time": "20:00", "kind": "gmail", "label": "Evening Gmail Sync & Portal Scrape"},
    {"id": "naukri_2000", "time": "20:00", "kind": "portal", "label": "Wave 3: Naukri (10)"},
]


def load_json(path, default):
    if not os.path.exists(path):
        return default
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def save_json(path, data):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)


def draft_pending_outreach(max_drafts=5):
    queue = load_json(QUEUE_PATH, [])
    resume_path = os.path.join(BASE_DIR, "Abhishek_Anand_Frontend_Resume.pdf")
    if not os.path.exists(resume_path):
        resume_path = os.path.join(BASE_DIR, "Abhishek_Anand_Resume.pdf")

    drafted_count = 0
    for item in queue:
        if drafted_count >= max_drafts:
            break
        if item.get("type") != "outreach" or not item.get("email") or item.get("drafted"):
            continue
        company_raw = item.get("company", "your team")
        first_name = company_raw.split("—")[1].strip().split(" ")[0] if "—" in company_raw else "Hiring Team"
        company_name = company_raw.split("—")[0].strip() if "—" in company_raw else company_raw
        title = item.get("title", "Frontend / React.js Developer")
        subject = f"Application for {title} | Immediate Joiner (3.5+ Yrs React/Next.js)"
        html_body = (
            f"<p>Hi {first_name},</p>"
            f"<p>I saw your hiring post for <strong>{title}</strong> at {company_name}. "
            f"I bring <strong>3.5+ years of production experience</strong> in React.js, Next.js, TypeScript, Redux Toolkit, and TanStack Query.</p>"
            f"<p>I am available <strong>immediately (0 days notice)</strong>. My resume is attached below. Looking forward to hearing from you!</p>"
            f"<p>Best regards,<br><strong>Abhishek Anand</strong><br>"
            f"+91-8839617601 | <a href=\"mailto:abhishek.anand.7601@gmail.com\">abhishek.anand.7601@gmail.com</a><br>"
            f"Portfolio: <a href=\"https://dev-abhishekanand.github.io/\">https://dev-abhishekanand.github.io/</a><br>"
            f"LinkedIn: <a href=\"https://www.linkedin.com/in/abhishekreactdeveloper/\">https://www.linkedin.com/in/abhishekreactdeveloper/</a></p>"
        )
        with tempfile.NamedTemporaryFile("w", suffix=".html", delete=False, encoding="utf-8") as tf:
            tf.write(html_body)
            tmp_path = tf.name
        try:
            res = subprocess.run(
                [
                    "gmail", "mutate", "create-draft",
                    "--to", item["email"],
                    "--subject", subject,
                    "--body-file", tmp_path,
                    "--html",
                    "--file", resume_path,
                ],
                capture_output=True,
                text=True,
                encoding="utf-8",
                timeout=30,
                shell=True,
            )
            if res.returncode == 0:
                item["drafted"] = True
                drafted_count += 1
                print(f" [Outreach Draft] Created Gmail draft for {item['email']} ({title})")
                time.sleep(1.5)
        except Exception as e:
            print(f" [Outreach Draft] Skipped {item.get('email')}: {e}")
        finally:
            if os.path.exists(tmp_path):
                os.remove(tmp_path)

    if drafted_count > 0:
        save_json(QUEUE_PATH, queue)
    return drafted_count


def main(force=False):
    now = datetime.now()
    today = now.strftime("%Y-%m-%d")
    current_hhmm = now.strftime("%H:%M")

    state = load_json(STATE_PATH, {"date": "", "completed": [], "pending_browser_waves": []})
    if state.get("date") != today:
        state = {"date": today, "completed": [], "pending_browser_waves": []}

    overdue = [
        slot
        for slot in SCHEDULE_SLOTS
        if slot["time"] <= current_hhmm and (force or slot["id"] not in state["completed"])
    ]

    if not overdue:
        print(f"[{now.strftime('%H:%M')}] All scheduled tasks up to {current_hhmm} are already completed for {today}.")
        return {"ok": True, "overdue": [], "pending_waves": state.get("pending_browser_waves", []), "drafted": 0}

    print(f"[{now.strftime('%H:%M')}] Found {len(overdue)} overdue task(s) for {today}:")
    ran_sync = False
    pending_waves = []
    drafted = 0

    for slot in overdue:
        print(f" - {slot['time']} | {slot['label']}")
        if slot["kind"] == "gmail":
            if not ran_sync:
                subprocess.run(["python", os.path.join(BASE_DIR, "sync_gmail_alerts.py")], cwd=BASE_DIR, check=False)
                run_scrape("all")
                drafted = draft_pending_outreach()
                ran_sync = True
            if slot["id"] not in state["completed"]:
                state["completed"].append(slot["id"])
        elif slot["kind"] == "portal":
            pending_waves.append({"id": slot["id"], "time": slot["time"], "label": slot["label"]})

    state["pending_browser_waves"] = pending_waves
    state["last_checked"] = now.strftime("%Y-%m-%d %H:%M")
    save_json(STATE_PATH, state)
    print(f"Catch-up complete. Drafted {drafted} outreach email(s). Pending browser waves: {len(pending_waves)}.")
    return {"ok": True, "overdue": [s["id"] for s in overdue], "pending_waves": pending_waves, "drafted": drafted}


if __name__ == "__main__":
    import sys
    main(force="--force" in sys.argv)
