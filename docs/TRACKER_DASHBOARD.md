# Local job discovery and application dashboard

This dashboard is the daily control centre for job discovery and application tracking. It uses the same private SQLite database as the command-line tracker:

`data/job_tracker.db`

## Start the dashboard (Windows)

### One-click start

Double-click:

`scripts\start_dashboard.bat`

It starts the local dashboard server and opens the dashboard in your browser. Keep the terminal window titled **My Job Tracker Dashboard** open while using it.

### Start from CMD

From the project folder:

```cmd
git pull origin master
python -m pytest -q
python scripts\tracker_dashboard.py
```

Open `http://127.0.0.1:8765`. Keep the terminal window open. Press `Ctrl+C` in that window to stop the server.

If port 8765 is already in use, start with `python scripts\tracker_dashboard.py --port 8766`; update the browser address accordingly.

## Daily workflow inside the dashboard

1. Click **Run job scanner in Command Prompt**. A separate Windows Command Prompt opens and runs `scripts\test_live_matching.py` through `scripts\run_dashboard_scan.py` using your local Python environment and local `config\profile.json`.
2. Watch the scanner output in that Command Prompt or the dashboard's **Latest scan output** panel. The dashboard shows running, completed, failed or interrupted status and refreshes automatically while a scan is active. It can take time because it queries multiple employer career systems. Do not close the scanner window until the scan finishes.
3. After the scan finishes, the dashboard shows the final status. Refresh once if needed; newly discovered vacancies, match scores and scan history are read from the same local database.
4. The main **Jobs to review and apply** list defaults to **Not applied**, so jobs you have already applied for disappear from this working list. Search and review the remaining jobs. The **Why this job matched / what to check** panel shows matched skills, matching notes, eligibility warnings, experience requirements and a description preview.
5. Click **Open job** to inspect the employer's listing. Click **Prepare application** to open the assisted application workflow in a separate Command Prompt and visible browser.
6. Review every prefilled field, complete unanswered questions and submit manually on the employer's website. The helper never clicks Submit.
7. After you actually submit an application on the employer website, return to the dashboard and change its status to **Applied**. It will leave the default jobs-to-apply list and be retained in the separate **Applied applications** section. Update the applied date, follow-up date, application source, application ID, recruiter, resume version and notes there. You can still choose **All application statuses** in the main filter to show every saved job together.
8. Review the follow-up panel and latest scan history. Use **Export applications CSV** for an Excel-compatible copy.
9. Check the **Scan health** banner and the **This week's funnel** panel: if scan health is **Stale** or **Failing**, fix discovery before applying to more jobs. Send any due referral/outreach follow-ups from the **Outreach & referral cadence** panel.

The dashboard also supports manual job entry, application history, status filtering and searching. The main list defaults to `not_applied`; all non-`not_applied` records remain in SQLite and are displayed separately in the Applied applications section (latest 100). The follow-up panel continues to show upcoming follow-ups.

### Daily priority shortlist

The top of the dashboard includes **Today's priority shortlist**, showing up to 10 un-applied strong or potential matches. It ranks saved jobs using a separate 0–100 review-priority score:

- 40 points: the scanner's existing match score (which already accounts for title, skills, experience and location eligibility).
- 25 points: title match against `target_roles` in the private `config/profile.json`, or a frontend / React / Next.js title signal.
- 20 points: matched profile skills saved with the job.
- 10 points: preferred-location fit, with lower credit for broad India / remote wording.
- 5 points: posting freshness, using the employer-provided publication date only.

Only jobs with a valid source-provided publication date from today through the previous 7 calendar days are eligible. A job exactly 7 days old is included; an 8-day-old job, future-dated job, or job with no reliable publication date is excluded. First-discovered time is never substituted for the employer's posting date. The scanner applies this cutoff before scoring and saving scan results, and the dashboard applies it again when building the shortlist. Rejected roles and jobs already moved into an application status are excluded. The shortlist respects the dashboard's current search, application-status and match-type filters. Each card explains its ranking signals and links to the employer listing or the existing **Prepare application** workflow. This score only orders manual review; it does not guarantee eligibility, verify that a vacancy is still open, or submit an application.

### Scan health banner and panel

The dashboard shows a scan health banner at the top and a **Scan health** panel after the scan output. States are **Healthy**, **Degraded**, **Stale**, **Failing** and **Idle**:

- **Healthy** - a recent scan fetched jobs with an acceptable per-company failure ratio.
- **Degraded** - jobs came back, but too many companies failed to respond.
- **Stale** - no usable scan inside the last 36 hours.
- **Failing** - consecutive scans fetched zero jobs.
- **Idle** - no scans have been recorded yet.

The panel shows the usable-run count, success rate, empty-run streak, the age of the last good scan and the companies that failed most recently. Unhealthy verdicts are appended to `logs/scan_alerts.log`. For an external check, run:

```cmd
python scripts\check_scan_health.py
```

It writes `data/scan_health_status.json` and exits with code `1` when action is needed, so Task Scheduler can react to it. Transient fetch errors are retried with exponential backoff; a scan that fetches nothing exits non-zero. Copy `config\scan.example.json` to `config\scan.json` to tune retries. See [SEARCH_STRATEGY.md](SEARCH_STRATEGY.md) for details.

### Outreach and referral cadence

Generate a message for a job already saved in the tracker:

```cmd
python scripts\outreach.py --url "https://careers.example.com/jobs/123" --channel referral --contact-name "Jane Doe" --contact-role "Senior Engineer" --save
```

The dashboard's **Outreach & referral cadence** panel lists active threads due in the next 7 days and offers a **Mark sent** button. Marking a thread sent advances the 3/4/7-day follow-up cadence. Nothing is sent automatically; review every message and send it yourself from LinkedIn or email.

### Weekly funnel report

The **This week's funnel** panel summarises applications, responses, interviews, offers, response rate, outreach sent and follow-ups due for the last 7 days, plus recommended next actions. **Download Markdown report** calls `/weekly-report` and saves the same report for your records.

To print or save it from CMD instead:

```cmd
python scripts\weekly_report.py
python scripts\weekly_report.py --days 30
```

Reports are written to `data/reports/weekly-YYYY-MM-DD.md`.

## Application assistant setup

The **Prepare application** button requires the private applicant profile and Playwright setup described in [APPLICATION_ASSISTANT.md](APPLICATION_ASSISTANT.md). If the setup is incomplete, the dashboard shows an error explaining what is missing.

## Start automatically when Windows starts (optional)

You can use Windows Task Scheduler so you do not need to double-click the launcher every day:

1. Open **Task Scheduler**.
2. Choose **Create Basic Task** and name it `My Job Tracker Dashboard`.
3. Set the trigger to **When I log on**.
4. Choose **Start a program**.
5. Browse to the project's `scripts\start_dashboard.bat`.
6. Finish and test the task.

The dashboard will start in a local console window and open the browser when you sign in. If the project folder is moved, update the task's program path.

## Can the whole application run on GitHub?

Not as a GitHub Pages site:

- GitHub Pages serves static files. It cannot execute this Python scanner, run the local SQLite database or provide the dynamic application-update backend.
- GitHub Actions can run Python scans on GitHub-hosted runners, including scheduled and manually triggered runs. Those runners are temporary; a persistent private application database would need a separate storage and synchronization design.
- A private repository is not a secure vault for personal profile files, resumes, credentials or the application database. Repository collaborators and configured automation may have access. Keep `config\profile.json`, `config\applicant.json`, resumes, database files and exports out of Git.
- GitHub Actions secrets are appropriate for credentials needed by a workflow, but they do not turn GitHub Pages into a private dynamic app.

For this setup, the local dashboard is the source of truth and runs scans against your local profile and database. GitHub remains the version-controlled home for application code and automated tests. The dashboard's GitHub link opens the repository's Actions area; it does not start a remote scan.

## Data and safety

- Server binds only to `127.0.0.1` / `localhost`; do not expose its port to the LAN or internet.
- No external JavaScript, analytics, cloud database or paid service is used by the local dashboard.
- Application submission and recruiter contact remain manual.
- Follow-up dates are displayed in the dashboard; the application does not send notifications automatically.
- Local data is saved immediately to `data/job_tracker.db`. Back up this file securely; never commit it.
- Dashboard scan status is stored in the ignored local file `data/dashboard_scan_status.json`; recent scanner output is stored in the ignored `data/dashboard_scan.log`. These files are local operational metadata, not job-tracker records.
