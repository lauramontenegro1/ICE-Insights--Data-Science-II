
import psycopg
import csv
from getpass import getpass
from pathlib import Path
from psycopg.conninfo import conninfo_to_dict


# 1. Project configuration

BASE_DIR = Path(__file__).resolve().parent

SQL_FILE = BASE_DIR / "sql/tasks_table.sql"
CSV_FILE = BASE_DIR / "structured_data/tasks.csv"

EXPECTED_HOST = (
    "ep-floral-glade-bhherlob."
    "c-10.eu-central-1.aws.neon.tech"
)

COLUMNS = [
    "task_description",
    "task_type",
    "importance",
    "source",
    "source_task_id",
    "source_version",
    "validation"
]

column_names = ", ".join(COLUMNS)


# 2. Validate local CSV

print("=== Local CSV Validation ===")

with CSV_FILE.open(
    "r", encoding="utf-8", newline=""
) as file:

    reader = csv.reader(file)

    if next(reader) != COLUMNS:
        raise ValueError("Unexpected CSV columns.")

    expected_count = sum(1 for row in reader)

if expected_count == 0:
    raise ValueError("The CSV file is empty.")

print("CSV columns: PASSED")
print("Expected records:", expected_count)


# 3. Secure database connection

DATABASE_URL = getpass(
    "\nEnter Neon connection string: "
)

connection_info = conninfo_to_dict(DATABASE_URL)

if connection_info.get("host") != EXPECTED_HOST:
    raise ValueError("Incorrect database endpoint.")

if connection_info.get("dbname") != "iceinsights":
    raise ValueError("Incorrect database name.")

print("Target branch endpoint: PASSED")


# 4. Connect to Neon

with psycopg.connect(
    DATABASE_URL,
    connect_timeout=15
) as conn:

    with conn.cursor() as cur:

        cur.execute("SELECT current_database();")

        if cur.fetchone()[0] != "iceinsights":
            raise ValueError("Unexpected database.")

        print("Database connection: SUCCESS")


        # 5. Create tasks table if necessary

        cur.execute(
            "SELECT to_regclass('public.tasks');"
        )

        if cur.fetchone()[0] is None:

            cur.execute(
                SQL_FILE.read_text(encoding="utf-8")
            )

            print("Tasks table created.")

        else:

            print("Tasks table already exists.")


        # 6. Record existing task IDs

        cur.execute("""
            SELECT source, source_task_id, id
            FROM public.tasks;
        """)

        previous_ids = {
            (source, source_id): task_id
            for source, source_id, task_id
            in cur.fetchall()
        }

        print("\nRecords before import:",
              len(previous_ids))


        # 7. Create temporary staging table

        cur.execute(f"""
            CREATE TEMP TABLE tasks_staging
            ON COMMIT DROP
            AS
            SELECT {column_names}
            FROM public.tasks
            WITH NO DATA;
        """)

        print("Temporary staging table created.")


        # 8. Copy CSV into staging table

        with cur.copy(f"""
            COPY tasks_staging ({column_names})
            FROM STDIN
            WITH (
                FORMAT CSV,
                HEADER TRUE,
                ENCODING 'UTF8'
            );
        """) as copy:

            with CSV_FILE.open("rb") as file:

                while chunk := file.read(65536):
                    copy.write(chunk)

        cur.execute("""
            SELECT COUNT(*)
            FROM tasks_staging;
        """)

        staging_count = cur.fetchone()[0]

        if staging_count != expected_count:
            raise ValueError(
                "Staging record count mismatch."
            )

        print("Staging records:", staging_count)
        print("CSV import into staging: PASSED")


        # 9. Insert new tasks

        cur.execute(f"""
            INSERT INTO public.tasks ({column_names})

            SELECT {column_names}
            FROM tasks_staging AS s

            WHERE NOT EXISTS (
                SELECT 1
                FROM public.tasks AS t
                WHERE t.source = s.source
                  AND t.source_task_id =
                      s.source_task_id
            )

            ORDER BY s.source, s.source_task_id

            ON CONFLICT (source, source_task_id)
            DO NOTHING;
        """)

        inserted_count = cur.rowcount

        print("\nNew tasks inserted:", inserted_count)


        # 10. Validate database records

        cur.execute("""
            SELECT COUNT(*)
            FROM public.tasks;
        """)

        final_count = cur.fetchone()[0]

        if final_count != expected_count:
            raise ValueError(
                "Final record count mismatch."
            )

        print("Final task records:", final_count)
        print("Record count validation: PASSED")


        # 11. Compare database data with CSV data

        cur.execute(f"""
            SELECT COUNT(*)
            FROM (
                SELECT {column_names}
                FROM tasks_staging

                EXCEPT

                SELECT {column_names}
                FROM public.tasks
            ) AS differences;
        """)

        differences = cur.fetchone()[0]

        if differences != 0:
            raise ValueError(
                "Database and CSV data differ."
            )

        print("CSV/database consistency: PASSED")


        # 12. Check generated task IDs

        cur.execute("""
            SELECT COUNT(*)
            FROM public.tasks
            WHERE id !~ '^TASK_[0-9]{6}$';
        """)

        invalid_ids = cur.fetchone()[0]

        if invalid_ids != 0:
            raise ValueError("Invalid task ID format.")

        print("Task ID format: PASSED")


        # 13. Check existing ID stability

        cur.execute("""
            SELECT source, source_task_id, id
            FROM public.tasks;
        """)

        current_ids = {
            (source, source_id): task_id
            for source, source_id, task_id
            in cur.fetchall()
        }

        for key, old_id in previous_ids.items():

            if current_ids.get(key) != old_id:
                raise ValueError(
                    "An existing task ID has changed."
                )

        print("Existing task ID stability: PASSED")


        # 14. Check missing values

        cur.execute("""
            SELECT
                COUNT(*) FILTER (
                    WHERE task_type IS NULL
                ),
                COUNT(*) FILTER (
                    WHERE importance IS NULL
                ),
                COUNT(*) FILTER (
                    WHERE source_version IS NULL
                )
            FROM public.tasks;
        """)

        missing_type, missing_importance, \
            missing_version = cur.fetchone()

        print("\n=== Missing Values ===")
        print("Task type:", missing_type)
        print("Importance:", missing_importance)
        print("Source version:", missing_version)


        # 15. Display sample database records

        cur.execute("""
            SELECT id, source_task_id,
                   task_type, validation
            FROM public.tasks
            ORDER BY id
            LIMIT 5;
        """)

        print("\n=== Sample Task Records ===")

        for row in cur.fetchall():
            print(row)


print("\nDatabase transaction committed.")
print("=== Task Import Completed ===")
