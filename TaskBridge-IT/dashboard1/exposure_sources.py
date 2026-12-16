"""Independent, source-specific exposure assessments; never impute between sources."""
from pathlib import Path
import os
import pandas as pd
from .analytics import prepare_tasks, categorize

SOURCES = ('ILO', 'OpenAI')
ILO_LOW = 0.40
ILO_HIGH = 0.60
ILO_CATEGORIES = ['Low', 'Moderate', 'High', 'Unknown']
# Keep old imports working for ILO.
CATEGORIES = ILO_CATEGORIES
OPENAI_CATEGORY_MAP = {
    0: 'No exposure (E0)',
    0.5: 'Tool-assisted exposure (E2)',
    1: 'Direct exposure (E1)',
}
OPENAI_CATEGORIES = [OPENAI_CATEGORY_MAP[1], OPENAI_CATEGORY_MAP[0.5],
                     OPENAI_CATEGORY_MAP[0], 'Unknown']


def categories_for(source):
    if source == 'ILO':
        return ILO_CATEGORIES.copy()
    if source == 'OpenAI':
        return OPENAI_CATEGORIES.copy()
    raise ValueError('Unsupported exposure source')
# dashboard1/dashboard1/exposure_sources.py -> repository root
DEFAULT_OPENAI_CSV = Path(__file__).resolve().parents[1] / 'cleaning_data' / 'ONET_task_ai_exposure.csv'


def openai_csv_path():
    return Path(os.environ.get('OPENAI_EXPOSURE_CSV') or DEFAULT_OPENAI_CSV).expanduser()


def read_openai_scores(path):
    """Use the team's existing cleaned CSV, not a new API/model call."""
    raw = pd.read_csv(path, dtype={'task_id': 'string'}, usecols=['task_id', 'openai_exposure_score'])
    raw['source_task_id'] = raw['task_id'].str.strip()
    raw = raw[raw['source_task_id'].notna() & raw['source_task_id'].ne('')].copy()
    raw['openai_exposure_score'] = pd.to_numeric(raw['openai_exposure_score'], errors='coerce')
    raw['openai_exposure_score'] = raw['openai_exposure_score'].where(raw['openai_exposure_score'].isin([0, .5, 1]))
    # Identical repeated scores are harmless; conflicting scores must not be arbitrarily chosen.
    conflicts = raw.groupby('source_task_id')['openai_exposure_score'].nunique(dropna=True)
    if (conflicts > 1).any():
        raise ValueError('Conflicting OpenAI scores for the same O*NET task ID')
    return raw.groupby('source_task_id', as_index=False)['openai_exposure_score'].first()


def combine_sources(tasks, openai_scores=None):
    out = prepare_tasks(tasks).rename(columns={'exposure_score': 'ilo_exposure_score'})
    if openai_scores is None:
        out['openai_exposure_score'] = float('nan')
        return out
    out['source_task_id'] = out['source_task_id'].astype('string').str.strip()
    scores = openai_scores.set_index('source_task_id')['openai_exposure_score']
    out['openai_exposure_score'] = out['source_task_id'].map(scores).where(out['source'].eq('O*NET'))
    return out


def source_view(tasks, source):
    if source not in SOURCES:
        raise ValueError('Unsupported exposure source')
    out = tasks.copy()
    out['exposure_score'] = out[f'{source.lower()}_exposure_score']
    out = prepare_tasks(out)
    if source == 'ILO':
        return categorize(out, ILO_LOW, ILO_HIGH)
    out['exposure_score'] = out['exposure_score'].where(out['exposure_score'].isin([0, .5, 1]))
    out['category'] = out['exposure_score'].map(OPENAI_CATEGORY_MAP).fillna('Unknown')
    return out

