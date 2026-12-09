"""Read-only time-share enrichment and descriptive weighted analytics."""
import pandas as pd
from .data import query

TIME_SHARE_SQL = """
SELECT occupation_id, task_id, antropic_exposure_score AS time_share
FROM public.antropic_task_exposure
WHERE occupation_id = %(occupation_id)s
"""


def get_time_shares(occupation_id):
    return query(TIME_SHARE_SQL, {'occupation_id': occupation_id})


def attach_time_shares(tasks, weights=None):
    out = tasks.copy()
    if weights is None or weights.empty:
        out['time_share'] = float('nan')
        return out
    keys = ['occupation_id', 'task_id']
    w = weights[keys + ['time_share']].copy()
    if w.duplicated(keys).any():
        raise ValueError('Duplicate occupation-task time shares')
    w['time_share'] = pd.to_numeric(w['time_share'], errors='coerce')
    w['time_share'] = w['time_share'].where(w['time_share'].between(0, 1))
    return out.merge(w, on=keys, how='left', validate='one_to_one', sort=False)


def weighted_summary(tasks):
    e = pd.to_numeric(tasks['exposure_score'], errors='coerce')
    w = pd.to_numeric(tasks['time_share'], errors='coerce')
    valid_w = w.between(0, 1)
    joint = valid_w & e.between(0, 1)
    known_mass = float(w[valid_w].sum())
    paired_mass = float(w[joint].sum())
    return {
        'mean': float((e[joint] * w[joint]).sum() / paired_mass) if paired_mass > 0 else None,
        'weight_count': int(valid_w.sum()), 'paired_count': int(joint.sum()),
        'total': len(tasks), 'known_mass': known_mass, 'paired_mass': paired_mass,
        'paired_weight_fraction': paired_mass / known_mass if known_mass > 0 else None,
    }


def prioritize_tasks(tasks):
    """Raw weighted contributions, not a validated risk or transformation score."""
    out = tasks.copy()
    e = pd.to_numeric(out['exposure_score'], errors='coerce')
    w = pd.to_numeric(out['time_share'], errors='coerce')
    out['exposure_contribution'] = (e * w).where(e.between(0, 1) & w.between(0, 1))
    return out.sort_values(['exposure_contribution', 'exposure_score', 'task_id'], ascending=[False, False, True], na_position='last')
