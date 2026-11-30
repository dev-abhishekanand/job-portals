import argparse
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from application_assistant.browser import prepare_application


def main():
    parser = argparse.ArgumentParser(
        description="Open a company application page and prefill known fields for your review."
    )
    parser.add_argument("--url", required=True, help="Original company job application URL")
    parser.add_argument(
        "--profile", default=str(PROJECT_ROOT / "config" / "applicant.json"),
        help="Path to your private applicant profile JSON",
    )
    args = parser.parse_args()
    try:
        prepare_application(args.url, args.profile)
    except (ValueError, FileNotFoundError, RuntimeError) as error:
        raise SystemExit(f"ERROR: {error}") from error


if __name__ == "__main__":
    main()
