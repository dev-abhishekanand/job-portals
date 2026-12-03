"""Generate and optionally publish today's domain-related LinkedIn post.

Publishing is disabled unless --apply is passed. The history database ensures
one post per day and rotates topics so the same topic is not reused inside the
configured cooldown window (seven days by default).
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from application_assistant.auto_apply.settings import (
    DEFAULT_AUTO_APPLY_CONFIG,
    load_settings,
)
from application_assistant.daily_post import run_daily_post


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--apply", action="store_true",
        help="Actually publish to LinkedIn. Without this flag only prints the draft.",
    )
    parser.add_argument(
        "--config", default=str(DEFAULT_AUTO_APPLY_CONFIG),
        help="Path to auto_apply.json (posting section).",
    )
    parser.add_argument("--profile", help="Override config/profile.json path.")
    parser.add_argument("--automation-db", help="Override the automation state database.")
    parser.add_argument("--topic", help="Force a topic instead of rotating.")
    args = parser.parse_args()

    settings = load_settings(args.config)
    if args.profile:
        settings["matching_profile"] = str(Path(args.profile).expanduser().resolve())
    if args.automation_db:
        settings["automation_db"] = str(Path(args.automation_db).expanduser().resolve())

    result = run_daily_post(
        settings=settings,
        submit=bool(args.apply),
        topic=args.topic,
    )
    print(f"status: {result.get('status')}")
    if result.get("topic"):
        print(f"topic: {result['topic']}")
    if result.get("reason"):
        print(f"reason: {result['reason']}")
    if result.get("text"):
        print("\n" + "-" * 60)
        print(result["text"])
        print("-" * 60)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
