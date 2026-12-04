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
from discovery.smartrecruiters import fetch_jobs as fetch_smartrecruiters_jobs
from discovery.workable import fetch_jobs as fetch_workable_jobs
from discovery.workday import fetch_jobs as fetch_workday_jobs
from discovery.custom_career_site import fetch_jobs as fetch_custom_career_site_jobs
from discovery.amazon import fetch_jobs as fetch_amazon_jobs
from discovery.atlassian import fetch_jobs as fetch_atlassian_jobs
from discovery.eightfold import fetch_jobs as fetch_eightfold_jobs
from discovery.oracle import fetch_jobs as fetch_oracle_jobs
from discovery.teamtailor import fetch_jobs as fetch_teamtailor_jobs
from discovery.jibe import fetch_jobs as fetch_jibe_jobs
from discovery.phenom import fetch_jobs as fetch_phenom_jobs
from discovery.deduplicator import deduplicate_jobs
from discovery.retry import fetch_with_retry
from matching.scorer import calculate_job_score
from matching.freshness import filter_fresh_jobs
from matching.region import filter_jobs_by_region
from tracking.store import JobTracker, DEFAULT_DB_PATH

DEFAULT_SCAN_SETTINGS = {
    "retry_attempts": 3,
    "retry_base_delay_seconds": 2.0,
    "retry_max_delay_seconds": 30.0,
}


def load_scan_settings(project_root=PROJECT_ROOT):
    """Load optional retry settings, falling back to safe defaults."""
    settings = dict(DEFAULT_SCAN_SETTINGS)
    path = project_root / "config" / "scan.json"
    if path.is_file():
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError, json.JSONDecodeError):
            payload = {}
        if isinstance(payload, dict):
            for key in settings:
                if key in payload:
                    settings[key] = payload[key]
    try:
        settings["retry_attempts"] = max(1, min(int(settings["retry_attempts"]), 6))
    except (TypeError, ValueError):
        settings["retry_attempts"] = DEFAULT_SCAN_SETTINGS["retry_attempts"]
    for key in ("retry_base_delay_seconds", "retry_max_delay_seconds"):
        try:
            settings[key] = max(0.0, float(settings[key]))
        except (TypeError, ValueError):
            settings[key] = DEFAULT_SCAN_SETTINGS[key]
    return settings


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
    if ats == "smartrecruiters":
        return fetch_smartrecruiters_jobs(board_slug, name)
    if ats == "workable":
        return fetch_workable_jobs(board_slug, name)
    if ats == "workday":
        return fetch_workday_jobs(board_slug, name)
    if ats == "amazon":
        return fetch_amazon_jobs(company.get("career_url", ""), name)
    if ats == "atlassian":
        return fetch_atlassian_jobs(company.get("career_url", ""), name)
    if ats == "eightfold":
        return fetch_eightfold_jobs(board_slug, name)
    if ats == "oracle":
        return fetch_oracle_jobs(board_slug, name)
    if ats == "teamtailor":
        return fetch_teamtailor_jobs(board_slug, name)
    if ats == "jibe":
        return fetch_jibe_jobs(board_slug, name)
    if ats == "phenom":
        return fetch_phenom_jobs(board_slug, name)
    if ats in ("customcareersite", "custom_career_site", "ownsite"):
        career_url = company.get("career_url", "").strip() or board_slug
        return fetch_custom_career_site_jobs(career_url, name)

    raise ValueError(f"Unsupported ATS: {ats}")


def main():
    config_dir = PROJECT_ROOT / "config"
    profile_path = config_dir / "profile.json"
    registry_path = config_dir / "companies.csv"

    if not profile_path.exists():
        print("ERROR: config/profile.json was not found.")
        raise SystemExit(1)
    if not registry_path.exists():
        print("ERROR: config/companies.csv was not found.")
        raise SystemExit(1)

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
        raise SystemExit(1)

    all_jobs = []
    company_counts = {}
    ats_counts = Counter()
    fetch_failures = []
    fetch_failure_details = []
    scan_settings = load_scan_settings()
    retry_attempts = int(scan_settings["retry_attempts"])

    print("\n========== FETCHING COMPANY JOBS ==========")
    for company in active_companies:
        name = company["company"].strip()
        ats = company["ats"].strip().lower()
        print(f"\nFetching: {name} ({ats.title()})")

        attempt_state = {"attempts": 1}

        def on_retry(error, next_attempt, delay, company_name=name):
            attempt_state["attempts"] = next_attempt
            print(
                f"  RETRY {next_attempt}/{retry_attempts} in {delay:.1f}s "
                f"for {company_name}: {error}"
            )

        try:
            jobs = fetch_with_retry(
                lambda selected=company: fetch_company_jobs(selected),
                attempts=retry_attempts,
                base_delay=scan_settings["retry_base_delay_seconds"],
                max_delay=scan_settings["retry_max_delay_seconds"],
                on_retry=on_retry,
            )
            all_jobs.extend(jobs)
            company_counts[name] = len(jobs)
            ats_counts[ats] += len(jobs)
            if attempt_state["attempts"] > 1:
                print(
                    f"Jobs fetched after {attempt_state['attempts']} attempts: "
                    f"{len(jobs)}"
                )
            else:
                print(f"Jobs fetched: {len(jobs)}")
        except Exception as error:
            print(
                f"FETCH FAILED after {attempt_state['attempts']} attempt(s): "
                f"{error}"
            )
            company_counts[name] = 0
            fetch_failures.append(name)
            fetch_failure_details.append({
                "company": name,
                "ats": ats,
                "error": str(error),
                "attempts": attempt_state["attempts"],
            })

    if not all_jobs and fetch_failures:
        print("\nNo jobs were returned and at least one company fetch failed.")
    elif not all_jobs:
        print("\nNo current job postings were returned by the configured companies.")

    unique_jobs = deduplicate_jobs(all_jobs)
    unique_jobs, stale_or_undated_count = filter_fresh_jobs(unique_jobs)
    print("\nFreshness filter: only postings published in the last 7 days are eligible.")
    print(f"Excluded as older than 7 days or missing a valid posting date: {stale_or_undated_count}")

    country = profile.get("country") or "India"
    unique_jobs, region_excluded_count = filter_jobs_by_region(
        unique_jobs, country=country
    )
    print(f"\nRegion filter: only {country} / Indian-subcontinent or remote roles are eligible.")
    print(f"Excluded as non-{country} locations: {region_excluded_count}")
    results = {"strong": [], "potential": [], "rejected": []}
    scored_items = []

    for job in unique_jobs:
        result = calculate_job_score(job, profile)
        item = {"job": job, "result": result}
        results[result["status"]].append(item)
        scored_items.append(item)

    tracker = JobTracker()
    scan_record = tracker.record_scan(
        scored_items,
        companies_scanned=len(company_counts),
        fetch_failures=len(fetch_failures),
        fetched_jobs=len(all_jobs),
        fetch_failure_details=fetch_failure_details,
    )
    print("\n========== PERSISTENT TRACKER ==========")
    print(f"Database: {DEFAULT_DB_PATH}")
    print(f"Scan status: {scan_record['scan_status']}")
    print(f"New jobs saved: {scan_record['new_count']}")
    print(f"Jobs without stable identity skipped: {scan_record['skipped_jobs']}")
    shortlisted_new = [
        item for item in scan_record["new_jobs"]
        if item["result"]["status"] in ("strong", "potential")
    ]
    shortlisted_new.sort(
        key=lambda item: item["result"]["score"], reverse=True
    )
    print("\nNewly discovered shortlisted jobs:")
    if not shortlisted_new:
        print("No new strong or potential matches in this scan.")
    for item in shortlisted_new:
        job = item["job"]
        result = item["result"]
        print(
            f"- [{result['status'].upper()} | {result['score']}/100] "
            f"{job.get('title', 'Untitled')} | {job.get('company', 'Unknown')}"
        )
        print(f"  {job.get('job_url', '')}")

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
    print(f"Fresh unique jobs:   {len(unique_jobs)}")
    print(f"Excluded by age/date:{stale_or_undated_count:5}")
    print(f"Excluded by region:  {region_excluded_count:5}")
    print(f"Strong matches:      {len(results['strong'])}")
    print(f"Potential matches:   {len(results['potential'])}")
    print(f"Rejected jobs:       {len(results['rejected'])}")
    print(
        f"Shortlisted jobs:    "
        f"{len(results['strong']) + len(results['potential'])}"
    )

    if fetch_failures:
        print("\nCompanies with fetch failures:")
        details_by_company = {
            item["company"]: item for item in fetch_failure_details
        }
        for name in fetch_failures:
            detail = details_by_company.get(name, {})
            attempts = detail.get("attempts", 1)
            error = detail.get("error", "unknown error")
            print(f"- {name} ({attempts} attempt(s)): {error}")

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

    if not all_jobs and fetch_failures:
        print(
            "\nSCAN FAILED: no jobs were fetched and at least one company "
            "failed. Check the failure details above and the scan health panel."
        )
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
