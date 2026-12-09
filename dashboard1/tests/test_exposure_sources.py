import pandas as pd
import pytest
from dashboard1.exposure_sources import read_openai_scores, combine_sources, source_view
from dashboard1.analytics import summarize


def task_data():
    return pd.DataFrame({'task_id':['a','b','c','d','e'], 'source_task_id':['001','002','003','004','005'], 'source':['O*NET']*4+['Other'], 'exposure_score':[.39,.40,.60,None,.59]})


def test_source_independence(tmp_path):
    f=tmp_path/'scores.csv'
    f.write_text('task_id,openai_exposure_score\n001,0\n002,0.5\n003,1\n004,1\n005,1\n')
    both=combine_sources(task_data(),read_openai_scores(f))
    ilo=source_view(both,'ILO'); ai=source_view(both,'OpenAI')
    assert ilo.category.tolist()==['Low','Moderate','High','Unknown','Moderate']
    assert ai.category.tolist()==['No exposure (E0)','Tool-assisted exposure (E2)','Direct exposure (E1)','Direct exposure (E1)','Unknown']
    assert summarize(ilo)['mean']==pytest.approx(.495)
    assert summarize(ai)['mean']==pytest.approx(.625)
    assert summarize(ai)['coverage']==.8
    assert pd.isna(ilo.loc[3,'exposure_score'])


def test_csv_update_recomputed(tmp_path):
    f=tmp_path/'scores.csv';f.write_text('task_id,openai_exposure_score\n001,0\n')
    assert summarize(source_view(combine_sources(task_data(),read_openai_scores(f)),'OpenAI'))['coverage']==.2
    f.write_text('task_id,openai_exposure_score\n001,0\n002,1\n')
    assert summarize(source_view(combine_sources(task_data(),read_openai_scores(f)),'OpenAI'))['coverage']==.4


def test_conflicting_csv_ids(tmp_path):
    f=tmp_path/'scores.csv';f.write_text('task_id,openai_exposure_score\n001,0\n001,1\n')
    with pytest.raises(ValueError): read_openai_scores(f)


def test_no_csv_preserves_ilo():
    both=combine_sources(task_data())
    assert summarize(source_view(both,'OpenAI'))['mean'] is None
    assert summarize(source_view(both,'ILO'))['scored']==4


def test_invalid_openai_score_and_duplicate_identical(tmp_path):
    f=tmp_path/'scores.csv';f.write_text('task_id,openai_exposure_score\n001,0\n001,0\n002,0.3\n')
    ai=source_view(combine_sources(task_data(),read_openai_scores(f)),'OpenAI')
    assert ai.category.tolist()==['No exposure (E0)','Unknown','Unknown','Unknown','Unknown']
    assert summarize(ai)['mean']==0
