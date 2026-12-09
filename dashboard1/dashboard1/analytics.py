"""Pure functions: calculate score availability, not probability of job loss."""
import pandas as pd


def prepare_tasks(df):
    out = df.copy()
    if out['task_id'].duplicated().any():
        raise ValueError('Duplicate task IDs: resolve upstream joins before calculating metrics.')
    out['exposure_score'] = pd.to_numeric(out['exposure_score'], errors='coerce')
    valid = out['exposure_score'].between(0, 1)
    out['exposure_score'] = out['exposure_score'].where(valid)
    return out


def summarize(df):
    scores = df['exposure_score'].dropna()
    n = len(df)
    m = len(scores)
    return {'total': n, 'scored': m, 'unknown': n-m,
            'mean': float(scores.mean()) if m else None,
            'coverage': m/n if n else None}


def categorize(df, low_cut, high_cut):
    """Only use agreed display bands; these are not official ILO grades."""
    if not 0 <= low_cut < high_cut <= 1:
        raise ValueError('Invalid thresholds.')
    out = df.copy()
    out['category'] = out['exposure_score'].map(
        lambda s: 'Unknown' if pd.isna(s) else ('Low' if s < low_cut else
                  'Moderate' if s < high_cut else 'High'))
    return out


def reviewed_transformations(changes, tasks, demo=False):
    """Live mode only shows accepted records, linked to a known original task.
    Demo records are illustrative; they are not research findings.
    """
    ids = set(tasks['task_id'])
    return [c for c in changes if c.get('task_id') in ids
            and c.get('transformed_task') and (demo or
                 (c.get('review_status') == 'Accepted' and c.get('source_title')
                  and c.get('source_url') and c.get('original_statement')))]


def supported_roles(roles, changes, demo=False):
    accepted = {c['transformation_id'] for c in changes if c.get('transformation_id')}
    return [r for r in roles if r.get('role_id') and r.get('title') and
            (demo or (r.get('review_status') == 'Accepted' and
             bool(set(r.get('transformation_ids', [])) & accepted)))]
