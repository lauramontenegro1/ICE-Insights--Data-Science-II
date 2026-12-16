"""
Import the task -> skill links into Neon.

Run it on the branch that already holds the tasks AND skills tables.
The CSV contains source IDs (O*NET task ID, ESCO skill URI); the database
looks up the internal IDs (TASK_..., SKILL_...) itself.

Same safety rules as the other team imports:
  - connection string typed in at runtime, never stored
  - one transaction: if any check fails, nothing is saved
  - safe to run again: existing links (and review decisions) are kept

Needs: python -m pip install "psycopg[binary]"
Run:   python import_task_skills.py
"""
import csv
from getpass import getpass
from pathlib import Path

import psycopg
from psycopg.conninfo import conninfo_to_dict

# 1. Configuration -------------------------------------------------------

BASE_DIR = Path(__file__).resolve().parent
SQL_FILE = BASE_DIR / "sql" / "task_skills_table.sql"
CSV_FILE = BASE_DIR / "structured_data" / "task_skills.csv"

# Host of the branch that holds tasks and skills (between "@" and "/"
# in its connection string, WITHOUT "-pooler"). Paste it here:
EXPECTED_HOST = "ep-raspy-river-bhchghgx.c-10.eu-central-1.aws.neon.tech"
EXPECTED_DB = "iceinsights"

COLUMNS = ["source_task_id", "source_skill_id", "similarity",
           "supporting_occupations", "method", "source", "validation"]


def count(cur, sql):
    cur.execute(sql)
    return cur.fetchone()[0]


# 2. Validate the local CSV ----------------------------------------------

print("=== Local CSV Validation ===")
with CSV_FILE.open("r", encoding="utf-8", newline="") as file:
    reader = csv.reader(file)
    if next(reader) != COLUMNS:
        raise ValueError("Unexpected CSV columns.")
    expected = sum(1 for _ in reader)
if expected == 0:
    raise ValueError("The CSV file is empty.")
print("CSV columns: PASSED")
print("Expected task-skill links:", expected)

if EXPECTED_HOST.startswith("PASTE"):
    raise ValueError("Set EXPECTED_HOST in import_task_skills.py first.")

# 3. Connect --------------------------------------------------------------

DATABASE_URL = getpass("\nEnter Neon connection string: ")
info = conninfo_to_dict(DATABASE_URL)
if info.get("host") != EXPECTED_HOST:
    raise ValueError("Incorrect database endpoint.")
if info.get("dbname") != EXPECTED_DB:
    raise ValueError("Incorrect database name.")
print("Target branch endpoint: PASSED")

with psycopg.connect(DATABASE_URL, connect_timeout=15) as conn:
    with conn.cursor() as cur:

        # 4. tasks and skills must be in THIS branch ---------------------
        for table in ("tasks", "skills"):
            cur.execute("SELECT to_regclass(%s);", (f"public.{table}",))
            if cur.fetchone()[0] is None:
                raise ValueError(f"Table '{table}' is missing in this branch.")
            print(f"{table}: {count(cur, f'SELECT COUNT(*) FROM public.{table}')} rows")

        # 5. Create the table if necessary --------------------------------
        cur.execute("SELECT to_regclass('public.task_skills');")
        if cur.fetchone()[0] is None:
            cur.execute(SQL_FILE.read_text(encoding="utf-8"))
            print("task_skills table created.")
        else:
            print("task_skills table already exists.")

        # 6. Load the CSV into a temporary staging table -----------------
        cur.execute("""
            CREATE TEMP TABLE task_skills_staging (
                source_task_id TEXT, source_skill_id TEXT,
                similarity NUMERIC, supporting_occupations INTEGER,
                method TEXT, source TEXT, validation TEXT
            ) ON COMMIT DROP;
        """)
        with cur.copy(
            f"COPY task_skills_staging ({', '.join(COLUMNS)}) FROM STDIN "
            "WITH (FORMAT CSV, HEADER TRUE, ENCODING 'UTF8')"
        ) as copy:
            with CSV_FILE.open("rb") as file:
                while chunk := file.read(65536):
                    copy.write(chunk)
        if count(cur, "SELECT COUNT(*) FROM task_skills_staging") != expected:
            raise ValueError("Staging count mismatch.")
        print("\nCSV import into staging: PASSED")

        # 7. Every task and skill must exist in the main tables -----------
        unmatched_tasks = count(cur, """
            SELECT COUNT(*) FROM task_skills_staging s
            WHERE NOT EXISTS (SELECT 1 FROM public.tasks t
                              WHERE t.source = 'O*NET'
                                AND t.source_task_id = s.source_task_id)""")
        unmatched_skills = count(cur, """
            SELECT COUNT(*) FROM task_skills_staging s
            WHERE NOT EXISTS (SELECT 1 FROM public.skills k
                              WHERE k.source = 'ESCO'
                                AND k.source_skill_id = s.source_skill_id)""")
        print("Unmatched tasks:", unmatched_tasks)
        print("Unmatched skills:", unmatched_skills)
        if unmatched_tasks or unmatched_skills:
            raise ValueError("Some source IDs are not in the main tables.")
        print("ID lookup: PASSED")

        # 8. Insert (existing rows, incl. review decisions, stay untouched)
        cur.execute("""
            INSERT INTO public.task_skills
                (task_id, skill_id, similarity, supporting_occupations,
                 method, source, validation)
            SELECT t.id, k.id, s.similarity, s.supporting_occupations,
                   s.method, s.source, s.validation
            FROM task_skills_staging s
            JOIN public.tasks t ON t.source = 'O*NET'
                               AND t.source_task_id = s.source_task_id
            JOIN public.skills k ON k.source = 'ESCO'
                                AND k.source_skill_id = s.source_skill_id
            ORDER BY t.id, k.id
            ON CONFLICT (task_id, skill_id) DO NOTHING;
        """)
        print("\nNew task-skill links:", cur.rowcount)

        # 9. Final checks ---------------------------------------------------
        final = count(cur, "SELECT COUNT(*) FROM public.task_skills")
        print("Task-skill links in database:", final)
        if final != expected:
            raise ValueError("Final count mismatch.")
        print("Record count validation: PASSED")

        cur.execute("""
            SELECT LEFT(t.task_description, 60), k.preferred_label, ts.similarity
            FROM public.task_skills ts
            JOIN public.tasks t ON t.id = ts.task_id
            JOIN public.skills k ON k.id = ts.skill_id
            ORDER BY ts.similarity DESC LIMIT 3;
        """)
        print("\n=== Sample task -> skill (highest similarity) ===")
        for row in cur.fetchall():
            print(row)

print("\nDatabase transaction committed.")
print("=== Task-Skill Import Completed ===")
