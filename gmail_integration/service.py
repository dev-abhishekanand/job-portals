"""Gmail API reader. Requires a local Desktop OAuth client and read-only scope."""

import base64
import re
from datetime import datetime, timezone
from difflib import SequenceMatcher
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
CREDENTIALS_PATH = PROJECT_ROOT / "config" / "gmail_credentials.json"
TOKEN_PATH = PROJECT_ROOT / "config" / "gmail_token.json"
SCOPES = ["https://www.googleapis.com/auth/gmail.readonly"]


def gmail_is_connected():
    return TOKEN_PATH.is_file() and CREDENTIALS_PATH.is_file()


def _decode_part(data):
    if not data:
        return ""
    try:
        return base64.urlsafe_b64decode(data + "=" * (-len(data) % 4)).decode("utf-8", errors="replace")
    except (ValueError, TypeError):
        return ""


def _extract_text(payload):
    chunks = []
    def visit(part):
        mime = part.get("mimeType", "")
        data = (part.get("body") or {}).get("data")
        if data and (mime == "text/plain" or not part.get("parts")):
            chunks.append(_decode_part(data))
        for child in part.get("parts", []) or []:
            visit(child)
    visit(payload or {})
    return " ".join(chunks)[:5000]


def _headers(payload):
    return {item.get("name", "").casefold(): item.get("value", "") for item in (payload or {}).get("headers", [])}


def _match_job(subject, snippet, body, jobs):
    text = " ".join((subject, snippet, body)).casefold()
    best, best_score = None, 0.0
    for job in jobs:
        company = (job.get("company") or "").strip().casefold()
        title = (job.get("title") or "").strip().casefold()
        if not company:
            continue
        company_words = [w for w in re.findall(r"[a-z0-9]+", company) if len(w) > 2]
        company_hit = bool(company_words) and all(word in text for word in company_words)
        title_words = [w for w in re.findall(r"[a-z0-9]+", title) if len(w) > 3]
        title_hit = any(word in text for word in title_words)
        title_score = SequenceMatcher(None, title, subject.casefold()).ratio() if title else 0
        score = 0.85 if company_hit else title_score * 0.55
        if company_hit and title_hit:
            score = 0.98
        if score > best_score:
            best, best_score = job, score
    return best if best_score >= 0.75 else None


def build_gmail_service():
    try:
        from google.auth.transport.requests import Request
        from google.oauth2.credentials import Credentials
        from google_auth_oauthlib.flow import InstalledAppFlow
        from googleapiclient.discovery import build
    except ImportError as error:
        raise RuntimeError("Gmail dependencies are missing. Install requirements-gmail.txt first.") from error
    creds = None
    if TOKEN_PATH.is_file():
        creds = Credentials.from_authorized_user_file(str(TOKEN_PATH), SCOPES)
    if creds and creds.expired and creds.refresh_token:
        creds.refresh(Request())
        TOKEN_PATH.write_text(creds.to_json(), encoding="utf-8")
    if not creds or not creds.valid:
        if not CREDENTIALS_PATH.is_file():
            raise FileNotFoundError("Missing config/gmail_credentials.json. Follow docs/GMAIL_INTEGRATION.md first.")
        flow = InstalledAppFlow.from_client_secrets_file(str(CREDENTIALS_PATH), SCOPES)
        creds = flow.run_local_server(port=0, access_type="offline", prompt="consent")
        TOKEN_PATH.parent.mkdir(parents=True, exist_ok=True)
        TOKEN_PATH.write_text(creds.to_json(), encoding="utf-8")
    return build("gmail", "v1", credentials=creds, cache_discovery=False)


def sync_gmail(tracker, store, initial_days=90, max_messages=500):
    service = build_gmail_service()
    last_sync = store.get_state("last_sync_epoch", "")
    query = f"after:{int(last_sync) - 86400}" if last_sync else f"newer_than:{int(initial_days)}d"
    query += " {subject:application subject:interview subject:assessment subject:offer subject:recruiter subject:position subject:application-update}"
    # Match against the complete tracker; a confirmation for an older job is
    # often outside the top 5,000 by score.
    jobs = tracker.list_jobs(limit=1_000_000)
    page_token, processed = None, 0
    pending_before = store.counts()["pending"]
    newest_epoch = int(last_sync or 0)
    while processed < max_messages:
        response = service.users().messages().list(userId="me", q=query, maxResults=min(100, max_messages - processed), pageToken=page_token).execute()
        for item in response.get("messages", []):
            raw = service.users().messages().get(userId="me", id=item["id"], format="full").execute()
            payload = raw.get("payload", {})
            headers = _headers(payload)
            subject, sender, snippet = headers.get("subject", ""), headers.get("from", ""), raw.get("snippet", "")
            body = _extract_text(payload)
            from gmail_integration.classifier import classify_email
            classification = classify_email(subject, sender, snippet, body)
            matched = _match_job(subject, snippet, body, jobs)
            millis = int(raw.get("internalDate", "0") or 0)
            received = datetime.fromtimestamp(millis / 1000, timezone.utc).isoformat(timespec="seconds") if millis else ""
            newest_epoch = max(newest_epoch, millis // 1000)
            store.save_message({
                "message_id": raw["id"], "thread_id": raw.get("threadId", ""), "received_at": received,
                "sender": sender[:300], "subject": subject[:500], "snippet": (snippet or body)[:1200],
                "gmail_url": f"https://mail.google.com/mail/u/0/#all/{raw['id']}", **classification,
                "matched_job_url": matched.get("job_url", "") if matched else "",
                "matched_company": matched.get("company", "") if matched else "",
                "matched_title": matched.get("title", "") if matched else "",
            })
            processed += 1
        page_token = response.get("nextPageToken")
        if not page_token:
            break
    if newest_epoch:
        store.set_state("last_sync_epoch", newest_epoch)
    store.set_state("last_sync_at", datetime.now(timezone.utc).isoformat(timespec="seconds"))
    store.set_state("last_sync_processed", processed)
    return {"processed": processed, "new_pending": max(0, store.counts()["pending"] - pending_before), "query": query}
