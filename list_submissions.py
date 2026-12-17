"""
List every submitted employee profile with the date and time it was submitted,
oldest first, and refresh datasets/profiles/submissions.csv.

    python list_submissions.py

This reads the profile files directly, so the backend does not need to be running.
While it runs, the same list is available from GET /api/profiles. The timestamps come
from the submittedAt field (UTC) of each datasets/profiles/profile_<ID>.json; dates and
times are shown in this computer's time zone.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "backend"))

import storage  # noqa: E402


def main() -> None:
    rows = storage.list_submissions()
    if not rows:
        print(f"No profiles found in {storage.PROFILES_DIR}")
        return
    width = max(len("Profile"), *(len(row["profileId"]) for row in rows))
    print(f"{'Profile'.ljust(width)}  Date        Time      Time zone  File")
    for row in rows:
        print(
            f"{row['profileId'].ljust(width)}  {row['submittedDate'] or '-':<10}  "
            f"{row['submittedTime'] or '-':<8}  {row['timeZone'] or '-':<9}  {row['file']}"
        )
    print(f"\n{len(rows)} submissions. Saved to {storage.write_submissions_log()}")


if __name__ == "__main__":
    main()
