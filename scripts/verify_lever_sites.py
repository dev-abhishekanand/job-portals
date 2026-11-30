
from discovery.lever import fetch_jobs


COMPANIES = [
    ("Drivetrain", "drivetrain"),
    ("CSC Generation", "cscgeneration-2"),
    ("Lingaro", "lingarogroup"),
]


for company_name, site in COMPANIES:
    print(f"\nChecking {company_name} ({site})")

    try:
        jobs = fetch_jobs(site, company_name)

        print(f"Jobs returned: {len(jobs)}")

        for job in jobs:
            title = job.get("title", "").lower()

            if any(
                keyword in title
                for keyword in (
                    "react",
                    "frontend",
                    "front end",
                    "next.js",
                    "next js"
                )
            ):
                print(
                    f"  MATCH: {job['title']} | "
                    f"{job['location']} | "
                    f"{job['workplace_type']}"
                )
                print(f"  URL: {job['job_url']}")

    except Exception as error:
        print(f"FAILED: {error}")

