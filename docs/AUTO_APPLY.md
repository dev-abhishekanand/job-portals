# Opt-in Naukri / LinkedIn auto-apply

This is a separate workflow from the conservative company-portal assistant in
`APPLICATION_ASSISTANT.md`. It uses a **visible, persistent browser profile**
that you log in to yourself, and it submits only when you pass `--apply` (or
explicitly set `dry_run` to `false` for the scheduler).

It does not store passwords, solve CAPTCHA/OTP, bypass anti-bot checks, or
apply through an external company site. If a portal shows a challenge, login
wall, or application limit, the run stops and hands control back to you.

## What it does

- **Naukri**: searches the configured roles/locations, opens only postings with
  an in-portal Apply button, fills fields that clearly match
  `config/applicant.json`, uploads the configured resume, and submits. Postings
  that say "Apply on company site" are skipped.
- **LinkedIn**: searches only `Easy Apply` jobs posted within the configured
  window (default: 3 days), completes the Easy Apply modal, and submits. Jobs
  older than the window or without Easy Apply are skipped.
- **Daily post**: generates one domain-related post per day from the skills and
  target roles in `config/profile.json`, publishes it once, and does not reuse
  the same topic inside the cooldown window (default: 7 days).

Both portals apply the existing India / subcontinent region gate, a target-role
title match, and a check against the tracker so an already-applied role is not
submitted again.

## One-time setup

```cmd
copy config\applicant.example.json config\applicant.json
copy config\auto_apply.example.json config\auto_apply.json
notepad config\applicant.json
notepad config\auto_apply.json
```

Fill in your verified applicant details and resume path. The default
`auto_apply.json` is a **dry run** (`"dry_run": true`).

Log in to each portal once. The browser session is saved locally in
`data/browser_profiles/` (ignored by Git):

```cmd
python scripts\auto_apply.py --portal naukri --login
python scripts\auto_apply.py --portal linkedin --login
```

Complete login, OTP, and any CAPTCHA yourself in the visible window. No
password is written to the project.

## Dry run first

```cmd
python scripts\auto_apply.py --portal naukri --slot morning
python scripts\auto_apply.py --portal linkedin --slot morning
python scripts\daily_linkedin_post.py
```

A dry run opens forms and reports what it would fill, but never clicks Submit
or Post, and it does not consume the real daily quota.

## Real runs

```cmd
python scripts\auto_apply.py --portal naukri --slot morning --apply
python scripts\auto_apply.py --portal naukri --slot afternoon --apply
python scripts\auto_apply.py --portal naukri --slot evening --apply
python scripts\auto_apply.py --portal linkedin --slot morning --apply
python scripts\daily_linkedin_post.py --apply
```

### Naukri quota

The default configuration enforces **50 successful in-portal applications per
day**, split as **30 morning / 10 afternoon / 10 evening**. Counts are stored in
`data/automation.db`; already-applied jobs and failed/prepared attempts do not
consume the successful-application quota.

### LinkedIn window

`linkedin.min_posted_age_days` is `1` and `linkedin.max_posted_age_days` is
`3`, so only jobs posted between one and three days ago are applied to. The
search URL asks LinkedIn for the last three days and the card parser checks the
displayed posting age again. Set `min_posted_age_days` to `0` if you also want
same-day postings. Easy Apply is always on in the default configuration.

## Scheduler

Run the scheduler once in a terminal, or add `scripts\start_auto_apply.bat` to
Windows Task Scheduler at logon. Edit the times in `config/auto_apply.json`.

```cmd
scripts\start_auto_apply.bat --apply
```

Without `--apply`, the scheduler obeys `"dry_run": true` from the config. If
you set `"dry_run": false`, the scheduler submits at the configured times
without needing the extra flag.

Default schedule:

| Time | Task |
| --- | --- |
| 09:00 | Naukri morning (30) |
| 10:00 | LinkedIn morning |
| 13:00 | Naukri afternoon (10) |
| 14:00 | LinkedIn afternoon |
| 18:00 | Naukri evening (10) |
| 19:00 | LinkedIn evening |
| 21:00 | Daily LinkedIn post |

## Daily post topic rotation

Topics come from `posting.topics` if set; otherwise they are derived from the
skills and target roles in `config/profile.json`. Add your own domain topics
to keep the rotation focused:

```json
"posting": {
  "topics": [
    "React performance",
    "Next.js rendering",
    "TypeScript design patterns",
    "Frontend accessibility",
    "Design systems"
  ],
  "cooldown_days": 7
}
```

The post history is stored in `data/automation.db`. A topic cannot be reused
inside the cooldown window. If the topic list is shorter than the cooldown, the
least recently used topic is chosen so the writer can continue daily after the
week is over.

## Safety and limits

- The browser is visible and uses your real logged-in session.
- The tool never enters a password or OTP.
- CAPTCHA, unusual-traffic pages, login walls, and portal quota messages stop
  the run.
- Required fields with no safe mapping are left for you; that job is recorded
  as `needs_review` and is not submitted. In particular, `applicant.json` has
  an empty `location` in the example, so fill it in if a portal requires a
  current-location answer.
- Do not run two browser jobs against the same persistent profile at the same
  time. The scheduler runs its tasks sequentially for this reason.
- Only one attempt per portal/job/day is recorded, and the tracker's applied
  status is checked before every submission.
- If LinkedIn does not show a confirmation after the Post click, the day is
  recorded as `unverified` rather than retried. Check your profile; if the post
  did not appear, delete that day's row from `daily_posts` in
  `data/automation.db` before running the post command again.
- Use this only where the portal's terms and automation controls permit it.
  You remain responsible for every application and post made by the account.
- Portal DOM selectors change. If a run reports `no in-portal Apply button`,
  `Easy Apply button not available`, or `post editor not found`, update the
  selectors in `application_assistant/auto_apply/naukri.py`,
  `linkedin.py`, or `application_assistant/daily_post.py`.
