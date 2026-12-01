"""Manually sync job-related Gmail messages into the local review queue."""
from pathlib import Path
import sys
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from gmail_integration.service import sync_gmail
from gmail_integration.store import GmailStore
from tracking.store import JobTracker
if __name__ == "__main__":
    try:
        result = sync_gmail(JobTracker(), GmailStore(), initial_days=90)
    except Exception as error:
        print(f"Gmail sync failed: {error}")
        raise SystemExit(1)
    print(f"Gmail sync complete: {result['processed']} messages checked; {result['new_pending']} new pending review items.")
