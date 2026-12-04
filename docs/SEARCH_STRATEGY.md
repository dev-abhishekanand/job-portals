# Search strategy: reliability, referrals and weekly review

Three additions close the biggest gaps in the daily job-search loop:

1. **Scan health** - know immediately when discovery stops working.
2. **Referral and outreach cadence** - turn cold applications into warm conversations.
3. **Weekly funnel report** - decide what to change from evidence, not guesswork.

Everything stays local. No message, application or email is sent automatically.

## 1. Scan health and failure alerting

The scanner now retries transient failures with exponential backoff and records
the per-company error in SQLite (`scan_failures`). A scan that fetches nothing
exits with a non-zero code instead of looking successful.

Optional tuning: copy `config/scan.example.json` to `config/scan.json` and edit:

```json
{
  "retry_attempts": 3,
  "retry_base_delay_seconds": 2.0,
  "retry_max_delay_seconds": 30.0
}
```

Health states shown on the dashboard:

- **Healthy** - a recent scan fetched jobs with an acceptable failure ratio.
- **Degraded** - jobs came back, but too many companies failed.
- **Stale** - no usable scan inside the last 36 hours.
- **Failing** - consecutive scans fetched zero jobs.
- **Idle** - no scans recorded yet.

Check health from CMD or Task Scheduler:

```cmd
python scripts\check_scan_health.py
```

Exit code `1` means action is needed. The command writes
`data/scan_health_status.json` and appends unhealthy verdicts to
`logs/scan_alerts.log`. Use `--json` for machine-readable output and
`--stale-hours 24` to tighten the window.

The dashboard also shows the health banner, success rate, empty-run streak and
the companies that failed most recently.

## 2. Referral and outreach cadence

Generate a message for any job already saved in the tracker:

```cmd
python scripts\outreach.py --url "https://careers.example.com/jobs/123" --channel linkedin_message --contact-name "Jane Doe" --contact-role "Engineering Manager"
```

Channels:

- `linkedin_connection` - short connection note, kept under LinkedIn's
  300-character limit.
- `linkedin_message` - direct message after connecting.
- `email` - subject plus body.
- `referral` - asks an employee for a referral.

Stages: `initial`, `follow_up_1`, `follow_up_2`, `final`.

Save the thread and schedule the cadence:

```cmd
python scripts\outreach.py --url "https://careers.example.com/jobs/123" --channel referral --contact-name "Jane Doe" --contact-role "Senior Engineer" --save
```

Cadence after each sent message:

| Sent stage | Next stage | Wait |
| --- | --- | --- |
| `initial` | `follow_up_1` | 3 days |
| `follow_up_1` | `follow_up_2` | 4 days |
| `follow_up_2` | `final` | 7 days |
| `final` | closed | - |

See what is due and regenerate the next message:

```cmd
python scripts\outreach.py --due
python scripts\outreach.py --sent <OUTREACH_ID>
python scripts\outreach.py --list
python scripts\outreach.py --history <OUTREACH_ID>
python scripts\outreach.py --close <OUTREACH_ID> --status replied
```

The dashboard lists due threads and provides a **Mark sent** button. The
generator only uses facts from `config/applicant.json`, `config/profile.json`
and the saved job row. Review every message before sending it.

## 3. Weekly funnel report

```cmd
python scripts\weekly_report.py
```

The report is printed and saved to `data/reports/weekly-YYYY-MM-DD.md`. It
contains:

- applications, responses, interviews, offers and rejections this week;
- response, interview and offer rates for the week's applications;
- discovery health and per-company scan failures;
- applications submitted and the current pipeline snapshot;
- concrete next actions such as "fix discovery first", "increase application
  volume", "shift to referrals" or "send due follow-ups".

Use `--days 30` for a monthly view, `--json` for automation and `--no-save` to
print without writing a file. The dashboard shows the same summary and a
**Download Markdown report** button.

## Suggested weekly routine

1. Run the scanner (or keep the scheduled scan running).
2. If the dashboard says **Stale** or **Failing**, fix discovery before
   increasing application volume.
3. Review the weekly report's recommended next actions.
4. Send all due referral/outreach follow-ups.
5. Apply to the top strong/potential roles, logging each application.
6. Aim for 10-15 targeted applications or referral conversations per week.

## Why these three

The tracker showed thousands of discovered jobs but very few applications.
Adding more sources would not fix that. Reliability protects the input,
referrals improve conversion, and the weekly report makes the bottleneck
visible so the next week's effort goes where it matters.
