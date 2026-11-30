import csv
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from discovery.smartrecruiters import verify_company


def main():
    registry = PROJECT_ROOT / "config" / "companies.csv"
    with registry.open("r", encoding="utf-8-sig", newline="") as file:
        companies = list(csv.DictReader(line for line in file if line.strip()))

    print("\n========== SMARTRECRUITERS BOARD VERIFICATION ==========")
    for company in companies:
        if company.get("ats", "").strip().lower() != "smartrecruiters":
            continue
        name = company["company"].strip()
        slug = company["board_slug"].strip()
        print(f"\nChecking: {name} ({slug})")
        try:
            count = verify_company(slug)
            print(f"API status: SUCCESS | Published postings: {count}")
            print("Registry status: VERIFIED")
        except Exception as error:
            print(f"API status: FAILED | {error}")
            print("Registry status: NOT VERIFIED")


if __name__ == "__main__":
    main()
