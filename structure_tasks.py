
import pandas as pd
from pathlib import Path


# 1. Project directory
BASE_DIR = Path(__file__).resolve().parent


# 2. Load datasets
tasks = pd.read_csv(
    BASE_DIR / "cleaning_data/tasks.csv",
    dtype=str
)

occupations = pd.read_csv(
    BASE_DIR / "cleaning_data/occupations.csv",
    dtype=str
)

raw_tasks = pd.read_csv(
    BASE_DIR / "datasets/ONET_task_statements.csv",
    dtype=str
)

crosswalk = pd.read_csv(
    BASE_DIR / "datasets/esco_onet_crosswalk.csv",
    dtype=str
)


# 3. Dataset overview
print("=== Dataset Overview ===")

print("Cleaned tasks:", tasks.shape)
print("Cleaned occupations:", occupations.shape)
print("Original O*NET tasks:", raw_tasks.shape)
print("ESCO-O*NET crosswalk:", crosswalk.shape)


# 4. Column names
print("\n=== Column Names ===")

print("Tasks:", tasks.columns.tolist())
print("Occupations:", occupations.columns.tolist())
print("Raw tasks:", raw_tasks.columns.tolist())
print("Crosswalk:", crosswalk.columns.tolist())



# 5. Data inspection
print("\n=== Data Inspection ===")

# Check missing values
print("\nMissing values:")
print(tasks.isna().sum())

# Check unique task IDs
print("\nTotal task records:", len(tasks))
print("Unique task IDs:", tasks["task_id"].nunique())

# Check duplicate occupation-task relationships
duplicate_count = tasks.duplicated(
    subset=[
        "occupation_id",
        "occupation_id_onet",
        "task_id"
    ]
).sum()

print("Duplicate relationships:", duplicate_count)

# Check task ID consistency
task_conflicts = (
    tasks.groupby("task_id")["occupation_id_onet"]
    .nunique()
    .gt(1)
    .sum()
)

print("Task IDs with multiple O*NET occupations:",
      task_conflicts)




# 6. Occupation reference validation
print("\n=== Occupation Validation ===")

invalid_occupations = tasks[
    ~tasks["occupation_id"].isin(
        occupations["occupation_id"]
    )
]

missing_occupations = occupations[
    ~occupations["occupation_id"].isin(
        tasks["occupation_id"]
    )
]

print("Invalid occupation references:",
      len(invalid_occupations))

print("Occupations with tasks:",
      tasks["occupation_id"].nunique())

print("Occupations without tasks:",
      len(missing_occupations))

print("\nOccupations without tasks:")
print(
    missing_occupations[
        ["occupation_id", "canonical_title"]
    ].to_string(index=False)
)



# 7. Original O*NET task validation
print("\n=== Original Task Validation ===")

# Rename original columns
raw_task_metadata = raw_tasks.rename(columns={
    "O*NET-SOC Code": "occupation_id_onet",
    "Task ID": "task_id",
    "Task": "original_task_description",
    "Task Type": "task_type"
})

# Select relevant columns
metadata = raw_task_metadata[[
    "occupation_id_onet",
    "task_id",
    "original_task_description",
    "task_type"
]]

# Check original task key uniqueness
print(
    "Duplicate source keys:",
    metadata.duplicated(
        subset=["occupation_id_onet", "task_id"]
    ).sum()
)

# Match cleaned tasks with original tasks
matched_tasks = tasks.merge(
    metadata,
    on=["occupation_id_onet", "task_id"],
    how="left",
    validate="many_to_one",
    indicator=True
)

print("\nMatching results:")
print(matched_tasks["_merge"].value_counts())

# Check changes in task descriptions
changed_descriptions = matched_tasks[
    (matched_tasks["_merge"] == "both") &
    (
        matched_tasks["task_description"] !=
        matched_tasks["original_task_description"]
    )
]

print("\nChanged descriptions:",
      len(changed_descriptions))

print("\nExamples of changed descriptions:")
print(
    changed_descriptions[[
        "task_id",
        "task_description",
        "original_task_description"
    ]].head(3).to_string(index=False)
)


# 8. Task type distribution
print("\n=== Task Type Distribution ===")

unique_matched_tasks = matched_tasks[
    matched_tasks["_merge"] == "both"
].drop_duplicates(
    subset=["occupation_id_onet", "task_id"]
)

print(
    unique_matched_tasks["task_type"]
    .value_counts(dropna=False)
)


# 9. Extract unique tasks
print("\n=== Unique Task Selection ===")

# Check that all source records are matched
assert matched_tasks["_merge"].eq("both").all()

# Check task identifiers and descriptions
required_columns = [
    "task_id",
    "occupation_id_onet",
    "original_task_description"
]

assert not matched_tasks[required_columns].isna().any().any()

# Check source task ID consistency
assert (
    matched_tasks.groupby("task_id")["occupation_id_onet"]
    .nunique().le(1).all()
)

# Extract unique tasks
unique_tasks = matched_tasks.drop_duplicates(
    subset=["task_id"]
).copy()

# Sort tasks by source ID
unique_tasks = unique_tasks.sort_values(
    "task_id"
).reset_index(drop=True)

# Validate uniqueness
assert unique_tasks["task_id"].is_unique

print("Original records:", len(matched_tasks))
print("Unique tasks:", len(unique_tasks))
print("Unique task IDs:", unique_tasks["task_id"].nunique())

print("\nSample unique tasks:")
print(
    unique_tasks[[
        "task_id",
        "original_task_description",
        "task_type"
    ]].head(5).to_string(index=False)
)


# 10. Build structured task table
print("\n=== Structured Task Table ===")

structured_tasks = pd.DataFrame({
    "task_description":
        unique_tasks["original_task_description"],

    "task_type":
        unique_tasks["task_type"],

    "importance":
        pd.NA,

    "source":
        "O*NET",

    "source_task_id":
        unique_tasks["task_id"],

    "source_version":
        pd.NA,

    "validation":
        "imported"
})

# Display structured table information
print("Structured table shape:", structured_tasks.shape)

print("\nColumns:")
print(structured_tasks.columns.tolist())

print("\nSample records:")
print(structured_tasks.head(5).to_string(index=False))

print("\nMissing values:")
print(structured_tasks.isna().sum())



# 11. Validate structured task table
print("\n=== Structured Table Validation ===")

# Check record count
assert len(structured_tasks) == tasks["task_id"].nunique()

# Check source ID uniqueness
assert not structured_tasks.duplicated(
    subset=["source", "source_task_id"]
).any()

# Check required fields
required_fields = [
    "task_description",
    "source",
    "source_task_id",
    "validation"
]

for column in required_fields:
    assert structured_tasks[column].notna().all()
    assert structured_tasks[column].str.strip().ne("").all()

# Check that all original task IDs are preserved
assert set(structured_tasks["source_task_id"]) == set(
    tasks["task_id"]
)

# Check original descriptions are preserved
assert structured_tasks["task_description"].equals(
    unique_tasks["original_task_description"]
)

print("Record count: PASSED")
print("Source ID uniqueness: PASSED")
print("Required fields: PASSED")
print("Source ID preservation: PASSED")
print("Original description preservation: PASSED")

print("\nAll structured table validations passed.")



# 12. Export structured task data
print("\n=== Data Export ===")

# Create output directory
OUTPUT_DIR = BASE_DIR / "structured_data"

OUTPUT_DIR.mkdir(
    parents=True,
    exist_ok=True
)

# Define output file
output_file = OUTPUT_DIR / "tasks.csv"

# Export structured tasks
structured_tasks.to_csv(
    output_file,
    index=False,
    encoding="utf-8",
    na_rep=""
)

print("Task table exported successfully.")
print("Output file:", output_file)
print("Exported records:", len(structured_tasks))



# 13. Validate exported CSV
print("\n=== Export Validation ===")

reloaded_tasks = pd.read_csv(
    output_file,
    dtype=str,
    keep_default_na=False
)

# Check dimensions
assert reloaded_tasks.shape == structured_tasks.shape

# Check column names
assert reloaded_tasks.columns.tolist() == (
    structured_tasks.columns.tolist()
)

# Compare exported data with original dataframe
expected = structured_tasks.astype("string").fillna("")

actual = reloaded_tasks.astype("string")

pd.testing.assert_frame_equal(
    expected,
    actual
)

print("Exported record count: PASSED")
print("Column structure: PASSED")
print("Exported data consistency: PASSED")
print("CSV round-trip validation: PASSED")



# 14. Generate validation report
print("\n=== Validation Report ===")

validation_report = pd.DataFrame([
    ["Original task relationships", len(tasks)],
    ["Unique tasks", len(structured_tasks)],
    ["Total occupations", len(occupations)],

    ["Occupations with tasks",
     tasks["occupation_id"].nunique()],

    ["Occupations without tasks",
     len(missing_occupations)],

    ["Occupation coverage (%)",
     round(
         tasks["occupation_id"].nunique()
         / len(occupations) * 100,
         2
     )],

    ["Duplicate relationships",
     duplicate_count],

    ["Invalid occupation references",
     len(invalid_occupations)],

    ["Unmatched source records",
     int(matched_tasks["_merge"].ne("both").sum())],

    ["Changed description records",
     len(changed_descriptions)],

    ["Missing task descriptions",
     structured_tasks["task_description"].isna().sum()],

    ["Missing task types",
     structured_tasks["task_type"].isna().sum()],

    ["Missing importance values",
     structured_tasks["importance"].isna().sum()],

    ["Missing source versions",
     structured_tasks["source_version"].isna().sum()],

    ["CSV round-trip validation", "PASSED"]

], columns=["metric", "value"])

validation_report.to_csv(
    OUTPUT_DIR / "task_validation_report.csv",
    index=False,
    encoding="utf-8"
)

# Export occupations without task associations
missing_occupations.to_csv(
    OUTPUT_DIR / "occupations_without_tasks.csv",
    index=False,
    encoding="utf-8"
)

print(validation_report.to_string(index=False))

print("\nValidation report exported successfully.")
print("Occupations without tasks exported successfully.")

print("\n=== Python Data Structuring Completed ===")
