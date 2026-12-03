"""Remove saved jobs whose locations are outside India / the subcontinent.

Existing databases can contain foreign roles saved before the region gate was
added.  The dashboard already hides them, and new scans no longer save them;
this script is an optional one-time cleanup.

Dry-run is the default.  Pass ``--apply`` to delete matching rows.
"""

from __future__ import annotations

import argparse
import sqlite3
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from matching.region import is_job_in_region
from tracking.store import DEFAULT_DB_PATH


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", type=Path, default=DEFAULT_DB_PATH)
    parser.add_argument(
        "--apply", action="store_true",
        help="Delete the matching rows instead of only reporting them.",
    )
    parser.add_argument(
        "--include-applied", action="store_true",
        help="Also remove non-India rows that already have an application status.",
    )
    args = parser.parse_args()

    if not args.db.is_file():
        print(f"Database not found: {args.db}")
        return 1

    connection = sqlite3.connect(args.db)
    connection.row_factory = sqlite3.Row
    try:
        rows = connection.execute(
            "SELECT identity_key, company, title, location, application_status "
            "FROM jobs"
        ).fetchall()
        excluded = [
            row for row in rows
            if not is_job_in_region(dict(row))
            and (args.include_applied or row["application_status"] == "not_applied")
        ]

        print(f"Scanned {len(rows)} saved jobs.")
        print(f"Non-India rows selected: {len(excluded)}")
        for row in excluded[:20]:
            print(
                f"- {row['company']} | {row['title']} | "
                f"{row['location'] or 'no location'} | {row['application_status']}"
            )
        if len(excluded) > 20:
            print(f"... and {len(excluded) - 20} more")

        if not args.apply:
            print("\nDry run only. Re-run with --apply to delete these rows.")
            return 0

        keys = [row["identity_key"] for row in excluded]
        placeholders = ",".join("?" for _ in keys)
        with connection:
            connection.execute(
                f"DELETE FROM jobs WHERE identity_key IN ({placeholders})", keys
            )
        print(f"\nDeleted {len(keys)} non-India jobs.")
        return 0
    finally:
        connection.close()


if __name__ == "__main__":
    raise SystemExit(main())
