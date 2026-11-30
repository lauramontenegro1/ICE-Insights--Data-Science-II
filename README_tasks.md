
# Task Table – TaskBridge IT

## 1. Objective

The objective of this module is to transform the cleaned
occupation-task dataset into an independent task entity
table and prepare it for integration with the occupation
and skill tables in the PostgreSQL database.

Only original source tasks are included at this stage.

## 2. Data Sources

- cleaning_data/tasks.csv
- cleaning_data/occupations.csv
- datasets/ONET_task_statements.csv
- datasets/esco_onet_crosswalk.csv

The preprocessing baseline is commit 178dba7 from
the pre_processing_data branch.

## 3. Data Processing

The following steps are performed:

1. Load the cleaned and original datasets.
2. Check missing values and duplicate relationships.
3. Validate occupation references.
4. Match cleaned tasks with original O*NET records.
5. Restore original task descriptions and punctuation.
6. Extract unique tasks.
7. Retrieve task types from the original dataset.
8. Add source and validation information.
9. Export the structured task table.
10. Validate CSV data consistency.

The original cleaned datasets remain unchanged.

## 4. Database Schema

Table: public.tasks

| Column | Data Type | Description |
|---|---|---|
| id | VARCHAR(20) | Internal task ID |
| task_description | TEXT | Original task description |
| task_type | TEXT | Core or Supplemental |
| importance | NUMERIC | Task importance rating |
| source | TEXT | Original data source |
| source_task_id | VARCHAR(20) | Original task ID |
| source_version | VARCHAR(20) | Source dataset version |
| validation | TEXT | Validation status |

The internal ID follows the TASK_000001 format and
is generated automatically using a PostgreSQL sequence.

The combination of source and source_task_id is unique.

## 5. Database Import

Database: iceinsights

Schema: public

Neon development branch: tasks-table

The import process uses Python and Psycopg.

Data is first copied into a temporary staging table
and then inserted into the final tasks table.

Existing records are not inserted again.
Existing internal IDs are preserved during repeated imports.

The importer validates the current dataset snapshot.
It does not automatically overwrite modified records
or remove obsolete tasks.

Database credentials are entered securely at runtime
and are not stored in the repository.

## 6. Validation Results

| Metric | Result |
|---|---:|
| Original occupation-task relationships | 23939 |
| Unique tasks | 4735 |
| Total occupations | 426 |
| Occupations with tasks | 393 |
| Occupations without tasks | 33 |
| Occupation coverage | 92.25% |
| Duplicate relationships | 0 |
| Invalid occupation references | 0 |
| Unmatched source records | 0 |
| Core tasks | 3505 |
| Supplemental tasks | 1039 |
| Missing task types | 191 |
| Missing importance values | 4735 |
| Missing source versions | 4735 |

The CSV round-trip validation, database consistency
validation and repeated import test passed.

## 7. Integration with the Occupations Table

The original ESCO occupation IDs are preserved in
the cleaned occupation-task dataset.

Future mapping tables can connect:

- cleaning_data/tasks.csv: occupation_id
  to occupations.esco_id

- cleaning_data/tasks.csv: task_id
  to tasks.source_task_id, with source = O*NET

Both tables use unique internal identifiers.

The source ID sets were verified against the current
Neon database snapshots using checksums.

All 23939 original occupation-task relationships
remain available for the next integration stage.

The occupation and task tables must be available
in the same database before foreign key relationships
can be established.

Existing internal IDs should be preserved during
database integration.

## 8. Current Limitations

- Importance ratings are not available in the
  current datasets.
- The exact O*NET release version is not confirmed.
- 191 tasks have no task type information.
- 33 occupations have no task associations.
- JRC tasks are not included at this stage.
- Mapping tables will be implemented separately.

Missing information is stored as SQL NULL.

## 9. Project Files

- structure_tasks.py
- sql/tasks_table.sql
- import_tasks.py
- verify_task_integration.py
- structured_data/tasks.csv
- structured_data/task_validation_report.csv
- structured_data/occupations_without_tasks.csv

## 10. How to Run

Required Python packages:

    python -m pip install pandas "psycopg[binary]"

Generate the structured task data:

    python structure_tasks.py

Create the database table and import the data:

    python import_tasks.py

Enter the Neon connection string when requested.

The import script checks the expected development
database endpoint before connecting.

Verify data integration:

    python verify_task_integration.py

The integration checksums correspond to the current
dataset snapshot and must be refreshed when the
source datasets change.
