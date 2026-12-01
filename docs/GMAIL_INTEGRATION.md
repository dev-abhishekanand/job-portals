# Gmail integration (local, read-only)

This integration reads job-search emails into a local review queue. It does not send, reply to, delete, archive, label, or modify Gmail messages. It never changes an application status automatically; you must approve each suggested update.

## 1. Create a Google OAuth Desktop client

1. Open https://console.cloud.google.com/ and create or select a project.
2. Open APIs & Services → Library, search for Gmail API, and enable it.
3. Open Google Auth Platform. Configure the consent screen with an app name and add your own email as a test user if the app is in Testing mode.
4. Open Clients → Create client → Desktop app.
5. Download the OAuth client JSON. Do not paste its contents into chat or commit it to Git.
6. Place the downloaded file at config/gmail_credentials.json inside your project folder. Create the config folder if needed.

The application requests only https://www.googleapis.com/auth/gmail.readonly. This is a mailbox-wide read permission at the Google OAuth level; the local search query limits which messages the app imports. Review Google's consent screen carefully before authorising.

## 2. Install and connect

From Command Prompt in the project folder, run:

    .venv\\Scripts\\python.exe -m pip install -r requirements-gmail.txt
    .venv\\Scripts\\python.exe scripts\\gmail_auth.py

A browser window opens for Google consent. Sign in to the Gmail account you want to use and approve the read-only permission. The local token is written to config/gmail_token.json.

## 3. Run a sync

    .venv\\Scripts\\python.exe scripts\\gmail_sync.py

The first sync checks up to 500 matching messages from the last 90 days. Later syncs use the saved last-sync timestamp with a one-day overlap; duplicate message IDs are updated rather than duplicated. Once connected, the dashboard automatically syncs at startup and every 12 hours while it remains open. You can also trigger a manual sync from the Gmail panel. The panel shows pending messages and allows explicit approval or ignore actions.

## Privacy and safety

- OAuth credentials and token remain on your computer and are ignored by Git.
- The shared repository contains no Gmail credentials or tokens.
- Only message metadata and a short snippet are stored in data/job_tracker.db; full message bodies are not stored.
- Imported messages are pending review. A proposed status is a suggestion, not an update.
- Disconnect by deleting config/gmail_token.json and revoke access from your Google Account's third-party connections page if desired.
