"""
File storage for submitted employee profiles.

Each profile is saved as <PROFILES_DIR>/profile_<profileId>.json with the time it was
submitted (UTC) in its submittedAt field. New profiles get the next free ID (CV01, CV02, ...).
<PROFILES_DIR>/submissions.csv lists every submission with its date and time, oldest first,
and is rebuilt after each save.

PROFILES_DIR is datasets/profiles in this repository unless the PROFILES_DIR environment
variable names another folder.
"""

from __future__ import annotations

import csv
import json
import os
import re
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional

REPO_ROOT = Path(__file__).resolve().parent.parent
PROFILES_DIR = Path(os.environ.get("PROFILES_DIR") or REPO_ROOT / "datasets" / "profiles")

PROFILE_ID_PATTERN = r"^[A-Za-z0-9_-]+$"
AUTO_ID_PREFIX = "CV"
_AUTO_ID_FILE = re.compile(rf"^profile_{AUTO_ID_PREFIX}(\d+)\.json$")

SUBMISSION_COLUMNS = ["profileId", "submittedAt", "submittedDate", "submittedTime", "timeZone", "file"]

# Requests are handled on several threads: one save at a time keeps IDs and the CSV consistent.
_save_lock = threading.Lock()


def _display_path(path: Path) -> str:
    try:
        return path.relative_to(REPO_ROOT).as_posix()
    except ValueError:  # PROFILES_DIR is outside the repository
        return str(path)


def _profile_path(profile_id: str) -> Path:
    return PROFILES_DIR / f"profile_{profile_id}.json"


def parse_timestamp(value: object) -> Optional[datetime]:
    """Read a submittedAt value such as 2026-12-09T23:45:34.556Z."""
    try:
        moment = datetime.fromisoformat(str(value).strip().replace("Z", "+00:00"))
    except ValueError:
        return None
    return moment if moment.tzinfo else moment.replace(tzinfo=timezone.utc)


def submission_record(record: dict, path: Path) -> Dict[str, str]:
    """
    The timestamp record of one submission. Date and time are in the time zone of the
    computer running the backend; submittedAt keeps the exact UTC time.
    """
    moment = parse_timestamp(record.get("submittedAt", ""))
    date = time = zone = ""
    if moment:
        local = moment.astimezone()
        offset = local.strftime("%z")
        date, time, zone = local.strftime("%Y-%m-%d"), local.strftime("%H:%M:%S"), f"UTC{offset[:3]}:{offset[3:]}"
    return {
        "profileId": str(record.get("profileId") or path.stem[len("profile_"):]),
        "submittedAt": str(record.get("submittedAt") or ""),
        "submittedDate": date,
        "submittedTime": time,
        "timeZone": zone,
        "file": _display_path(path),
    }


def _read(path: Path) -> dict:
    try:
        record = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return record if isinstance(record, dict) else {}


def list_submissions() -> List[Dict[str, str]]:
    """One timestamp record per saved profile, oldest first; profiles without a valid timestamp last."""
    rows = [(submission_record(_read(path), path)) for path in PROFILES_DIR.glob("profile_*.json")]

    def order(row: Dict[str, str]):
        moment = parse_timestamp(row["submittedAt"])
        return (moment is None, moment.timestamp() if moment else 0.0, row["profileId"])

    return sorted(rows, key=order)


def get_profile(profile_id: str) -> Optional[dict]:
    """The saved profile, or None if there is none with this ID."""
    if not re.fullmatch(PROFILE_ID_PATTERN, profile_id):
        return None
    path = _profile_path(profile_id)
    if not path.is_file():
        return None
    return json.loads(path.read_text(encoding="utf-8"))


def write_submissions_log() -> str:
    """Rebuild submissions.csv from the profile files and return its path."""
    PROFILES_DIR.mkdir(parents=True, exist_ok=True)
    path = PROFILES_DIR / "submissions.csv"
    temp = path.with_suffix(".csv.tmp")
    # utf-8-sig so Excel opens it correctly; written to a temp file first so it is never half-written
    with open(temp, "w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=SUBMISSION_COLUMNS)
        writer.writeheader()
        writer.writerows(list_submissions())
    os.replace(temp, path)
    return _display_path(path)


def _next_profile_number() -> int:
    numbers = [
        int(match.group(1))
        for path in PROFILES_DIR.glob(f"profile_{AUTO_ID_PREFIX}*.json")
        if (match := _AUTO_ID_FILE.match(path.name))
    ]
    return max(numbers, default=0) + 1


def save_profile(profile: dict) -> Dict[str, str]:
    """
    Save a new profile under the next free ID with the current time as submittedAt,
    refresh submissions.csv and return the submission's timestamp record.
    Existing files are never overwritten.
    """
    submitted_at = datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")
    with _save_lock:
        PROFILES_DIR.mkdir(parents=True, exist_ok=True)
        number = _next_profile_number()
        while True:
            profile_id = f"{AUTO_ID_PREFIX}{number:02d}"
            path = _profile_path(profile_id)
            # profileId first and submittedAt last, as in the existing profile files
            record = {"profileId": profile_id, **profile, "submittedAt": submitted_at}
            record["profileId"] = profile_id
            try:
                # "x" fails if the file exists, so even another process saving at once cannot clash
                with open(path, "x", encoding="utf-8", newline="\n") as f:
                    json.dump(record, f, ensure_ascii=False, indent=2)
                    f.write("\n")
                break
            except FileExistsError:
                number += 1
        try:
            write_submissions_log()
        except OSError:
            pass  # the profile is saved; the CSV is rebuilt on the next save or by list_submissions.py
    return submission_record(record, path)
