import csv
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from discovery.greenhouse import fetch_jobs as fetch_greenhouse
from discovery.lever import fetch_jobs as fetch_lever
from discovery.ashby import fetch_jobs as fetch_ashby
from discovery.smartrecruiters import verify_company as verify_smartrecruiters
from discovery.workable import fetch_jobs as fetch_workable
from discovery.workday import verify_company as verify_workday
from discovery.custom_career_site import verify_company as verify_custom_career_site
from discovery.amazon import verify_company as verify_amazon
from discovery.atlassian import verify_company as verify_atlassian
from discovery.eightfold import verify_company as verify_eightfold
from discovery.oracle import verify_company as verify_oracle
from discovery.teamtailor import verify_company as verify_teamtailor
from discovery.jibe import verify_company as verify_jibe
from discovery.phenom import verify_company as verify_phenom


def main():
    registry_path = PROJECT_ROOT / "config" / "companies.csv"
    with registry_path.open("r", encoding="utf-8-sig", newline="") as file:
        companies = list(csv.DictReader(line for line in file if line.strip()))

    connectors = {
        "greenhouse": fetch_greenhouse,
        "lever": fetch_lever,
        "ashby": fetch_ashby,
        "workable": fetch_workable,
    }

    print("\n========== COMPANY REGISTRY VERIFICATION ==========")
    verified_active = 0
    failed_active = 0
    verified_candidates = 0
    unverified_candidates = 0
    for company in companies:
        name = company["company"].strip()
        ats = company["ats"].strip().lower()
        slug = company["board_slug"].strip()
        is_active = company.get("active", "").strip().lower() == "true"
        state_label = "ACTIVE" if is_active else "INACTIVE CANDIDATE"
        print(f"\nChecking: {name} ({ats}) [{state_label}] | {slug}")
        try:
            if ats == "smartrecruiters":
                count = verify_smartrecruiters(slug)
            elif ats == "workday":
                count = verify_workday(slug)
            elif ats == "amazon":
                count = verify_amazon(company.get("career_url", ""))
            elif ats == "atlassian":
                count = verify_atlassian(company.get("career_url", ""))
            elif ats == "eightfold":
                count = verify_eightfold(slug)
            elif ats == "oracle":
                count = verify_oracle(slug)
            elif ats == "teamtailor":
                count = verify_teamtailor(slug)
            elif ats == "jibe":
                count = verify_jibe(slug)
            elif ats == "phenom":
                count = verify_phenom(slug)
            elif ats in ("customcareersite", "custom_career_site", "ownsite"):
                career_url = company.get("career_url", "").strip() or slug
                count = verify_custom_career_site(career_url)
            elif ats in connectors:
                count = len(connectors[ats](slug, name))
            else:
                raise ValueError(f"Unsupported ATS: {ats}")
            print("API status: SUCCESS")
            print(f"Jobs returned: {count}")
            print("Registry status: VERIFIED")
            if is_active:
                verified_active += 1
            else:
                verified_candidates += 1
        except Exception as error:
            print("API status: FAILED")
            print(f"Reason: {error}")
            print("Registry status: NOT VERIFIED")
            if is_active:
                failed_active += 1
            else:
                unverified_candidates += 1

    print("\n========== VERIFICATION SUMMARY ==========")
    print(f"Active boards verified: {verified_active}")
    print(f"Active board failures: {failed_active}")
    print(f"Inactive candidates with usable feeds: {verified_candidates}")
    print(f"Inactive candidates still needing adapters: {unverified_candidates}")
    print(f"Total registry entries: {len(companies)}")


if __name__ == "__main__":
    main()
