
import pandas as pd
import hashlib
from pathlib import Path


BASE_DIR = Path(__file__).resolve().parent


# 1. Load local datasets

tasks = pd.read_csv(
    BASE_DIR / "cleaning_data/tasks.csv",
    dtype=str
)

occupations = pd.read_csv(
    BASE_DIR / "cleaning_data/occupations.csv",
    dtype=str
)

structured_tasks = pd.read_csv(
    BASE_DIR / "structured_data/tasks.csv",
    dtype=str
)


# 2. Generate ID checksums

def calculate_checksum(ids):
    sorted_ids = sorted(ids.unique())
    joined_ids = "|".join(sorted_ids)

    return hashlib.md5(
        joined_ids.encode("utf-8")
    ).hexdigest()


# 3. Neon checksums for the current snapshot

NEON_OCCUPATION_CHECKSUM = (
    "fedc8f3330f7ba992b1f9e663c5d01e9"
)

NEON_TASK_CHECKSUM = (
    "d18c985c1b62a99d475615ac39e1f90e"
)


# 4. Compare local and Neon IDs

assert occupations["occupation_id"].notna().all()
assert occupations["occupation_id"].is_unique

assert structured_tasks["source_task_id"].notna().all()
assert structured_tasks["source_task_id"].is_unique

local_occ_checksum = calculate_checksum(
    occupations["occupation_id"]
)

local_task_checksum = calculate_checksum(
    structured_tasks["source_task_id"]
)

print("=== Integration Validation ===")

print("\nLocal occupation checksum:",
      local_occ_checksum)

assert local_occ_checksum == NEON_OCCUPATION_CHECKSUM

print("Laura's occupation IDs: PASSED")

print("\nLocal task checksum:",
      local_task_checksum)

assert local_task_checksum == NEON_TASK_CHECKSUM

print("Neon task IDs: PASSED")


# 5. Validate original relationships

assert tasks["occupation_id"].isin(
    occupations["occupation_id"]
).all()

assert tasks["task_id"].isin(
    structured_tasks["source_task_id"]
).all()

print("\nOccupation references: PASSED")
print("Task references: PASSED")

print("Preserved source relationships:", len(tasks))

print("\nAll integration checks passed.")
