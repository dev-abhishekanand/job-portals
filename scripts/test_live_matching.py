import csv
import json
import sys
from collections import Counter
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from discovery.greenhouse import fetch_jobs as fetch_greenhouse_jobs
from discovery.lever import fetch_jobs as fetch_lever_jobs
from discovery.ashby import fetch_jobs as fetch_ashby_jobs
from discovery.deduplicator import deduplicate_jobs
from matching.scorer import calculate_job_score


def fetch_company_jobs(company):
    """Choose the correct connector based on the company's ATS."""
    name = company["company"].strip()
    ats = company["ats"].strip().lower()
    board_slug = company["board_slug"].strip()

    if ats == "greenhouse":
        return fetch_greenhouse_jobs(board_slug, name)
    if ats == "lever":
        return fetch_lever_jobs(board_slug, name)
    if ats == "ashby":
        return fetch_ashby_jobs(board_slug, name)

    raise ValueError(f"Unsupported ATS: {ats}")


def main():
    config_dir = PROJECT_ROOT / "config"
    profile_path = config_dir / "profile.json"
    registry_path = config_dir / "companies.csv"

    if not profile_path.exists():
        print("ERROR: config/profile.json was not found.")
        return
    if not registry_path.exists():
        print("ERROR: config/companies.csv was not found.")
        return

    with profile_path.open("r", encoding="utf-8") as file:
        profile = json.load(file)

    with registry_path.open("r", encoding="utf-8-sig", newline="") as file:
        reader = csv.DictReader(line for line in file if line.strip())
        companies = list(reader)

    active_companies = [
        company for company in companies
        if company.get("active", "").strip().lower() == "true"
    ]
    if not active_companies:
        print("ERROR: No active companies in companies.csv.")
        return

    all_jobs = []
    company_counts = {}
    ats_counts = Counter()
    fetch_failures = []

    print("\n========== FETCHING COMPANY JOBS ==========")
    for company in active_companies:
        name = company["company"].strip()
        ats = company["ats"].strip().lower()
        print(f"\nFetching: {name} ({ats.title()})")

        try:
            jobs = fetch_company_jobs(company)
            all_jobs.extend(jobs)
            company_counts[name] = len(jobs)
            ats_counts[ats] += len(jobs)
            print(f"Jobs fetched: {len(jobs)}")
        except Exception as error:
            print(f"FETCH FAILED: {error}")
            company_counts[name] = 0
            fetch_failures.append(name)

    if not all_jobs:
        print("\nNo jobs could be fetched.")
        return

    unique_jobs = deduplicate_jobs(all_jobs)
    results = {"strong": [], "potential": [], "rejected": []}

    for job in unique_jobs:
        result = calculate_job_score(job, profile)
        results[result["status"]].append({"job": job, "result": result})

    for category in results.values():
        category.sort(
            key=lambda item: item["result"]["score"],
            reverse=True
        )

    print("\n========== COMPANY FETCH SUMMARY ==========")
    for company, count in company_counts.items():
        print(f"{company}: {count} jobs")

    print("\n========== ATS SOURCE SUMMARY ==========")
    for ats, count in sorted(ats_counts.items()):
        print(f"{ats.title()}: {count} jobs")

    print("\n========== MATCHING SUMMARY ==========")
    print(f"Companies scanned:   {len(company_counts)}")
    print(f"Fetch failures:      {len(fetch_failures)}")
    print(f"Total fetched:       {len(all_jobs)}")
    print(f"Unique jobs:         {len(unique_jobs)}")
    print(f"Strong matches:      {len(results['strong'])}")
    print(f"Potential matches:   {len(results['potential'])}")
    print(f"Rejected jobs:       {len(results['rejected'])}")
    print(
        f"Shortlisted jobs:    "
        f"{len(results['strong']) + len(results['potential'])}"
    )

    if fetch_failures:
        print("\nCompanies with fetch failures:")
        for name in fetch_failures:
            print(f"- {name}")

    rejection_counts = Counter()
    for item in results["rejected"]:
        for reason in item["result"]["rejection_reasons"]:
            rejection_counts[reason] += 1

    print("\n========== TOP REJECTION REASONS ==========")
    for reason, count in rejection_counts.most_common(10):
        print(f"{count:4} jobs: {reason}")

    def display_jobs(category_name, category_jobs, limit=10):
        print(f"\n========== {category_name} ==========")
        if not category_jobs:
            print("No jobs found.")
            return

        for index, item in enumerate(category_jobs[:limit], start=1):
            job = item["job"]
            result = item["result"]
            print(f"\n{index}. {job['title']}")
            print(f"   Company: {job['company']}")
            print(f"   Source: {job['source']}")
            print(f"   Score: {result['score']}/100")
            print(f"   Location: {job['location'] or 'Not specified'}")
            print(
                f"   Workplace: "
                f"{job['workplace_type'] or 'Not specified'}"
            )
            print(
                f"   Experience: "
                f"{job['min_experience']} - {job['max_experience']}"
            )
            print(
                f"   Skills: "
                f"{', '.join(result['matched_skills']) or 'None'}"
            )
            print(
                f"   Reasons: "
                f"{'; '.join(result['match_reasons']) or 'None'}"
            )
            print(f"   URL: {job['job_url']}")

    display_jobs("STRONG MATCHES - PRIORITY REVIEW", results["strong"])
    display_jobs("POTENTIAL MATCHES - MANUAL REVIEW", results["potential"])

    # Show relevant frontend roles even when an eligibility rule rejects them.
    frontend_terms = ("frontend", "front end", "react", "next.js", "next js")
    relevant_rejections = [
        item for item in results["rejected"]
        if any(
            term in item["job"].get("title", "").lower()
            for term in frontend_terms
        )
    ]

    print("\n========== RELEVANT ROLES EXCLUDED FROM SHORTLIST ==========")
    if not relevant_rejections:
        print("No frontend/React-titled rejected roles found.")
    else:
        for item in relevant_rejections[:20]:
            job = item["job"]
            result = item["result"]
            reasons = "; ".join(result["rejection_reasons"])
            print(
                f"- {job['company']} | {job['title']} | "
                f"{job['location'] or 'Location unknown'}"
            )
            print(f"  Reason: {reasons}")
            print(f"  URL: {job['job_url']}")


if __name__ == "__main__":
    main()
