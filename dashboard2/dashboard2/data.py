"""Read-only Neon access for the Learning Path dashboard.

Same rules as Dashboard 1: the connection string comes from a local .env
file (DATABASE_URL), every query runs in a READ ONLY transaction, and the
app never creates or changes tables.
"""
import os

import pandas as pd


def query(sql, params=None):
    """Run one read-only SQL query and return the result as a DataFrame."""
    import psycopg
    from psycopg.rows import dict_row

    url = os.environ.get("DATABASE_URL")
    if not url:
        raise ValueError("DATABASE_URL is missing. Configure a local .env file.")
    with psycopg.connect(url, connect_timeout=10, row_factory=dict_row) as conn:
        with conn.cursor() as cur:
            cur.execute("SET TRANSACTION READ ONLY")
            cur.execute(sql, params)
            cols = [c.name for c in cur.description]
            return pd.DataFrame(cur.fetchall(), columns=cols)


def existing_tables():
    """Names of all tables in the connected branch (public schema)."""
    df = query("""SELECT table_name FROM information_schema.tables
                  WHERE table_schema = 'public'""")
    return set(df["table_name"])


def table_columns(table):
    df = query("""SELECT column_name FROM information_schema.columns
                  WHERE table_schema = 'public' AND table_name = %(t)s""",
               {"t": table})
    return set(df["column_name"])


# --------------------------------------------------------------------------
# The occupation -> skill table was created directly in Neon by a teammate,
# so its exact name/columns are detected instead of assumed. Only names from
# these fixed lists are ever put into SQL.
OCC_SKILL_TABLES = ["occupations_skills", "occupation_skills"]
OCC_COLUMN = ["occupation_id"]
SKILL_COLUMN = ["skill_id"]
RELATION_COLUMN = ["relation_type", "occupation_skill_relation_type",
                   "relationship_type", "relation"]


def _pick(options, available, what):
    for name in options:
        if name in available:
            return name
    raise ValueError(f"Could not find the {what} column. "
                     f"Columns found: {sorted(available)}")


def occupation_skill_source(tables=None):
    """Find the occupation->skill table and its column names."""
    tables = tables if tables is not None else existing_tables()
    table = next((t for t in OCC_SKILL_TABLES if t in tables), None)
    if table is None:
        raise ValueError("No occupation-skill table found in this branch.")
    cols = table_columns(table)
    return {
        "table": table,
        "occ": _pick(OCC_COLUMN, cols, "occupation"),
        "skill": _pick(SKILL_COLUMN, cols, "skill"),
        "relation": _pick(RELATION_COLUMN, cols, "essential/optional"),
    }


def get_occupations():
    return query("SELECT id AS occupation_id, title FROM public.occupations "
                 "ORDER BY title, id;")


def get_occupation_skills(occupation_id, source):
    """All skills of one occupation, with essential/optional and skill details."""
    sql = f"""
        SELECT DISTINCT
               k.id AS skill_id,
               k.preferred_label AS skill,
               k.description,
               k.skill_type,
               k.reuse_level,
               k.is_ai_related,
               os.{source['relation']} AS relation_type
        FROM public.{source['table']} AS os
        JOIN public.skills AS k ON k.id = os.{source['skill']}
        WHERE os.{source['occ']} = %(occupation_id)s
        ORDER BY k.preferred_label;
    """
    return query(sql, {"occupation_id": occupation_id})


def get_skill_labels(skill_ids):
    """Preferred + alternative names, used to match skills to courses."""
    if not skill_ids:
        return pd.DataFrame(columns=["skill_id", "label"])
    return query("SELECT skill_id, label FROM public.skill_labels "
                 "WHERE skill_id = ANY(%(ids)s);", {"ids": list(skill_ids)})


def get_tasks_for_skills(occupation_id, skill_ids, tables=None):
    """Tasks of the target occupation that use each skill (from task_skills).

    Optional: returns an empty table until task_skills and occupations_task
    are both in the connected branch. Rejected links are never shown.
    """
    tables = tables if tables is not None else existing_tables()
    empty = pd.DataFrame(columns=["skill_id", "task_description", "similarity"])
    if not skill_ids or not {"task_skills", "occupations_task", "tasks"} <= tables:
        return empty
    return query("""
        SELECT ts.skill_id, t.task_description, ts.similarity
        FROM public.task_skills AS ts
        JOIN public.occupations_task AS ot
          ON ot.task_id = ts.task_id AND ot.occupation_id = %(occ)s
        JOIN public.tasks AS t ON t.id = ts.task_id
        WHERE ts.skill_id = ANY(%(ids)s) AND ts.validation <> 'rejected'
        ORDER BY ts.skill_id, ts.similarity DESC;
    """, {"occ": occupation_id, "ids": list(skill_ids)})
