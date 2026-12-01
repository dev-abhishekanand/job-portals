"""Launch the local Gmail Desktop OAuth consent flow."""
from pathlib import Path
import sys
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from gmail_integration.service import build_gmail_service
if __name__ == "__main__":
    build_gmail_service()
    print("Gmail read-only authorisation completed. Token saved locally in config/gmail_token.json.")
