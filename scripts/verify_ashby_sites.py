import csv
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from discovery.ashby import fetch_jobs


def main():
    registry = PROJECT_ROOT / "config" / "companies.csv"
    with registry.open("r", encoding="utf-8-sig", newline="") as file:
        rows = csv.DictReader(line for line in file if line.strip())
        companies = [
            row for row in rows
            if row.get("ats", "").strip().lower() == "ashby"
        ]

    if not companies:
        print("No Ashby boards are listed in config/companies.csv.")
        return

    print("\n========== ASHBY BOARD VERIFICATION ==========")
    for company in companies:
        name = company["company"].strip()
        board = company["board_slug"].strip()
        print(f"\nChecking {name} ({board})")
        try:
            jobs = fetch_jobs(board, name)
            print("API status: SUCCESS")
            print(f"Jobs returned: {len(jobs)}")
            print("Registry status: VERIFIED")
            for job in jobs:
                print(f"  - {job['title']} | {job['location']}")
        except Exception as error:
            print("API status: FAILED")
            print(f"Reason: {error}")
            print("Registry status: NOT VERIFIED")


if __name__ == "__main__":
    main()
