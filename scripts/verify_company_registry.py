
import csv
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from discovery.greenhouse import fetch_jobs


def main():
    registry_path = PROJECT_ROOT / "config" / "companies.csv"

    with registry_path.open(
        "r", encoding="utf-8-sig", newline=""
    ) as file:
        reader = csv.DictReader(
            line for line in file if line.strip()
        )
        companies = list(reader)

    print("\n========== COMPANY REGISTRY VERIFICATION ==========")

    for company in companies:
        name = company["company"].strip()
        ats = company["ats"].strip()
        board_slug = company["board_slug"].strip()

        if ats.lower() != "greenhouse":
            print(f"\nSKIPPED: {name} - unsupported ATS: {ats}")
            continue

        print(f"\nChecking: {name}")
        print(f"Board: {board_slug}")

        try:
            jobs = fetch_jobs(board_slug, name)

            print("API status: SUCCESS")
            print(f"Jobs returned: {len(jobs)}")
            print("Registry status: VERIFIED")

        except Exception as error:
            print("API status: FAILED")
            print(f"Reason: {error}")
            print("Registry status: NOT VERIFIED")


if __name__ == "__main__":
    main()
