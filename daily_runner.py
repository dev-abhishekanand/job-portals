import json
import os
import subprocess
from datetime import datetime

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
STATE_PATH = os.path.join(BASE_DIR, "last_run_state.json")

SCHEDULE_SLOTS = [
    {"id": "gmail_0800", "time": "08:00", "kind": "gmail", "label": "Morning Gmail Sync"},
    {"id": "naukri_0830", "time": "08:30", "kind": "portal", "label": "Wave 1: Naukri (30) + LinkedIn + Hirist + Cutshort"},
    {"id": "gmail_1400", "time": "14:00", "kind": "gmail", "label": "Midday Gmail Sync"},
    {"id": "naukri_1400", "time": "14:00", "kind": "portal", "label": "Wave 2: Naukri (10)"},
    {"id": "gmail_2000", "time": "20:00", "kind": "gmail", "label": "Evening Gmail Sync"},
    {"id": "naukri_2000", "time": "20:00", "kind": "portal", "label": "Wave 3: Naukri (10)"},
]


def load_state():
    if not os.path.exists(STATE_PATH):
        return {"date": "", "completed": []}
    with open(STATE_PATH, "r", encoding="utf-8") as f:
        return json.load(f)


def save_state(state):
    with open(STATE_PATH, "w", encoding="utf-8") as f:
        json.dump(state, f, indent=2)


def main():
    now = datetime.now()
    today = now.strftime("%Y-%m-%d")
    current_hhmm = now.strftime("%H:%M")

    state = load_state()
    if state.get("date") != today:
        state = {"date": today, "completed": []}

    overdue = [
        slot
        for slot in SCHEDULE_SLOTS
        if slot["time"] <= current_hhmm and slot["id"] not in state["completed"]
    ]

    if not overdue:
        print(f"[{now.strftime('%H:%M')}] All scheduled tasks up to {current_hhmm} are already completed for {today}.")
        return

    print(f"[{now.strftime('%H:%M')}] Found {len(overdue)} overdue task(s) for {today}:")
    for slot in overdue:
        print(f" - {slot['time']} | {slot['label']}")
        if slot["kind"] == "gmail":
            subprocess.run(["python", os.path.join(BASE_DIR, "sync_gmail_alerts.py")], cwd=BASE_DIR, check=False)
            state["completed"].append(slot["id"])

    save_state(state)
    print("Catch-up check complete. Portal browser waves due are logged in last_run_state.json.")


if __name__ == "__main__":
    main()
