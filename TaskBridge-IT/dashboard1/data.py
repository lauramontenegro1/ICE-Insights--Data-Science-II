"""Read-only Neon adapter and clearly fictional demo data."""
from pathlib import Path
import json
import os
import pandas as pd

OCC_SQL = """
SELECT id AS occupation_id, title
FROM public.occupations ORDER BY title, id;
"""
TASK_SQL = """
SELECT ot.occupation_id, ot.task_id,
       t.task_description, t.task_type, t.source, t.source_task_id,
       e.ilo_exposure_score AS exposure_score,
       e.task_description_ilo AS ilo_task_description,
       e.match_datasets_task_ilo AS semantic_similarity
FROM public.occupations_task AS ot
JOIN public.tasks AS t ON t.id = ot.task_id
LEFT JOIN public.ilo_exposure AS e ON e.id = ot.task_id
WHERE ot.occupation_id = %(occupation_id)s
ORDER BY ot.task_id;
"""
PROFILE_SQL = """
SELECT current_occupation_id
FROM public.user_profiles WHERE profile_id = %(profile_id)s;
"""
TASK_COLUMNS = ['occupation_id','task_id','task_description','task_type','source',
                'source_task_id','exposure_score','ilo_task_description','semantic_similarity']


def query(sql, params=None):
    """Use a team-approved read-only role on the correct Neon branch."""
    import psycopg
    from psycopg.rows import dict_row
    url = os.environ.get('DATABASE_URL')
    if not url:
        raise ValueError('DATABASE_URL is missing. Configure a local .env file.')
    with psycopg.connect(url, connect_timeout=10, row_factory=dict_row) as conn:
        with conn.cursor() as cur:
            cur.execute('SET TRANSACTION READ ONLY')
            cur.execute(sql, params)
            cols = [c.name for c in cur.description]
            return pd.DataFrame(cur.fetchall(), columns=cols)


def get_profile_occupation(profile_id):
    """occupations.id chosen in the employee profile form (None if the profile has none)."""
    df = query(PROFILE_SQL, {'profile_id': profile_id})
    value = df['current_occupation_id'].iloc[0] if not df.empty else None
    return None if value is None or pd.isna(value) else str(value)


def get_occupations(mode):
    if mode == 'Demo':
        return pd.DataFrame([{'occupation_id':'DEMO_TESTER','title':'Software Tester'}])
    return query(OCC_SQL)


def get_tasks(mode, occupation_id):
    if mode == 'Demo':
        rows = [
            ('DEMO_T1','Design test cases',.78,'Create test scenarios',.92),
            ('DEMO_T2','Analyse test results',.65,'Analyse test results',.96),
            ('DEMO_T3','Execute automated tests',.54,'Run automated tests',.90),
            ('DEMO_T4','Communicate with stakeholders',.22,'Discuss results with stakeholders',.85),
            ('DEMO_T5','Maintain test documentation',None,None,None),
        ]
        return pd.DataFrame([(occupation_id,i,t,'Demo','Synthetic',None,s,d,m)
                             for i,t,s,d,m in rows],columns=TASK_COLUMNS)
    return query(TASK_SQL, {'occupation_id':occupation_id})


def get_engine_outputs(mode, occupation_id):
    """Local JSON adapter; replace with team-approved Engine 3/4/5 functions later.
    No demo records are loaded in live mode, even if a real engine output is missing.
    """
    if mode == 'Demo':
        path = Path(__file__).parent / 'demo_engine_outputs.json'
    else:
        setting = os.environ.get('ENGINE_OUTPUTS_FILE')
        if not setting:
            return [], []
        path = Path(setting)
    payload = json.loads(path.read_text(encoding='utf-8'))
    if mode != 'Demo' and payload.get('data_kind') != 'real':
        raise ValueError('Live mode requires data_kind=real; demo files are not allowed.')
    if mode == 'Demo' and payload.get('data_kind') != 'demo':
        raise ValueError('Demo mode requires demo data.')
    if payload.get('occupation_id') != occupation_id:
        return [], []
    changes = payload.get('transformations', [])
    roles = payload.get('roles', [])
    return changes, roles
