# Local application tracker guide

For the browser-based interface, see [TRACKER_DASHBOARD.md](TRACKER_DASHBOARD.md).

The tracker stores jobs and application records in the local SQLite database:

`data/job_tracker.db`

The database, private profile, resume files and exports are local-only and must remain excluded from Git. Scanning a job again updates its job details and match score but does not overwrite the application status or application metadata.

## Daily workflow

### 1. Review new jobs

Run the scanner first:

```cmd
python scripts\test_live_matching.py
```

Then review strong and potential matches:

```cmd
python scripts\job_tracker.py list --match strong
python scripts\job_tracker.py list --match potential
```

### 2. Save a job that the scanner did not find

This is useful for a role discovered manually on a company career page, referral, recruiter message or another source:

```cmd
python scripts\job_tracker.py add --company "Example Corp" --title "React Developer" --url "https://careers.example.com/jobs/123" --location "Noida" --source "company-careers"
```

### 3. Record that you applied

After you have actually submitted the application on the employer's portal:

```cmd
python scripts\job_tracker.py apply --url "https://careers.example.com/jobs/123" --applied-at 2026-11-30 --follow-up 2026-12-07 --applied-via "Company career page" --application-id "REQ-123" --recruiter "Recruiter name" --resume-version "frontend-v3.pdf" --notes "Submitted; confirmation email received"
```

Do not mark a role as applied before submitting it. The tracker does not submit applications.

### 4. Update progress when the employer responds

Use one of these statuses:

- `applied`: application submitted.
- `assessment`: assessment/test received or in progress.
- `interview`: interview process started.
- `offer`: offer received.
- `rejected`: employer rejected the application.
- `withdrawn`: you withdrew.
- `not_applied`: not yet submitted.

Example:

```cmd
python scripts\job_tracker.py update --url "https://careers.example.com/jobs/123" --status assessment --notes "Online assessment received; deadline 5 Dec"
python scripts\job_tracker.py update --url "https://careers.example.com/jobs/123" --status interview --follow-up 2026-12-08 --notes "Technical interview completed; waiting for feedback"
```

Each update is written to application history. Rescans do not reset it.

### 5. Review your pipeline and follow-ups

```cmd
python scripts\job_tracker.py dashboard
python scripts\job_tracker.py applications
python scripts\job_tracker.py applications --status interview
python scripts\job_tracker.py follow-ups --days 7
python scripts\job_tracker.py history --url "https://careers.example.com/jobs/123"
```

The dashboard counts applications by status and shows follow-ups due today or earlier. Follow-up dates are reminders to review and contact the employer; the tool does not send messages.

### 6. Export an Excel-compatible application sheet

```cmd
python scripts\job_tracker.py export --applications --output data\applications.csv
```

Open `data\applications.csv` in Excel. It includes company, role, job URL, status, applied date, follow-up date, source, application reference, recruiter, resume version, notes and match score.

To export all discovered jobs instead:

```cmd
python scripts\job_tracker.py export --output data\all_jobs.csv
```

## Suggested routine

- After each scan: review strong/potential matches and save relevant roles.
- Immediately after each actual submission: run `apply` once.
- When you receive an assessment/interview/rejection/offer: run `update`.
- Every morning: run `dashboard` and `follow-ups --days 7`.
- Once a week: export applications CSV and review the pipeline.

## Privacy and backup

The SQLite database contains personal job-search history, recruiter names, application references and notes. Keep it on your computer. Do not commit it to GitHub or place it in a public folder. For backup, copy `data\job_tracker.db` to a private external drive or encrypted backup location.
