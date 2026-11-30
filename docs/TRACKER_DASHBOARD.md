# Local browser dashboard

The application tracker has a browser interface backed by the same private SQLite database used by the command-line tracker:

`data/job_tracker.db`

## Start the dashboard (Windows CMD)

From the project folder, with your virtual environment active:

```cmd
git pull origin master
python scripts\tracker_dashboard.py
```

Open this address in your browser:

`http://127.0.0.1:8765`

Keep the terminal window open while using the dashboard. Press `Ctrl+C` in that window to stop it.

If port 8765 is already in use, choose another local port:

```cmd
python scripts\tracker_dashboard.py --port 8766
```

## Dashboard features

- Pipeline totals for applied, assessment, interview, offer, rejected and withdrawn applications.
- Search by company, job title, location or notes.
- Filter jobs by application status.
- Update application status, applied date, follow-up date, application source, application ID, recruiter, resume version and notes.
- View the status-change history for each job.
- Add a job manually when the scanner did not find it.
- Export the application pipeline to an Excel-compatible CSV file.

Changes are saved immediately to `data/job_tracker.db`; the dashboard and CLI share the same data.

## Privacy and safety

- The server binds only to `127.0.0.1` / `localhost`. It refuses non-loopback host settings.
- Do not expose port 8765 (or an alternate dashboard port) to your LAN or the public internet.
- No external JavaScript, analytics, cloud database or paid service is used.
- The dashboard does not submit applications, send recruiter messages or send follow-up notifications.
- Use the dashboard only on a computer you trust. Keep the database and exported CSV private and out of Git.

For the command-line workflow and full application tracking fields, see [APPLICATION_TRACKER.md](APPLICATION_TRACKER.md).
