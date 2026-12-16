import pandas as pd
import pytest
from dashboard1.data import get_tasks, get_engine_outputs
from dashboard1.analytics import prepare_tasks,summarize,categorize,reviewed_transformations,supported_roles


def test_demo_metrics():
    tasks=prepare_tasks(get_tasks('Demo','DEMO_TESTER'))
    s=summarize(tasks)
    assert s['total']==5 and s['scored']==4 and s['unknown']==1
    assert s['mean']==pytest.approx(.5475)
    assert s['coverage']==pytest.approx(.8)
    assert categorize(tasks,.4,.7)['category'].value_counts().to_dict()=={'Moderate':2,'High':1,'Low':1,'Unknown':1}


def test_unknown_not_zero():
    tasks=prepare_tasks(pd.DataFrame({'task_id':['1','2'],'exposure_score':[None,None]}))
    assert summarize(tasks)['mean'] is None
    assert summarize(tasks)['coverage']==0


def test_duplicates_and_invalid():
    with pytest.raises(ValueError):
        prepare_tasks(pd.DataFrame({'task_id':['1','1'],'exposure_score':[.1,.2]}))
    tasks=prepare_tasks(pd.DataFrame({'task_id':['1','2'],'exposure_score':[1.2,-1]}))
    assert summarize(tasks)['scored']==0


def test_review_status():
    tasks=prepare_tasks(get_tasks('Demo','DEMO_TESTER'))
    changes,roles=get_engine_outputs('Demo','DEMO_TESTER')
    assert len(reviewed_transformations(changes,tasks,True))==3
    assert reviewed_transformations(changes,tasks,False)==[]
    assert supported_roles(roles,changes,False)==[]


def test_live_no_mock_fallback(monkeypatch):
    monkeypatch.delenv('ENGINE_OUTPUTS_FILE',raising=False)
    assert get_engine_outputs('Neon (read only)','DEMO_TESTER')==([],[])


def test_fresh_database_read_recalculates_coverage(monkeypatch):
    """Two reads model a committed upstream update; no stale query cache."""
    from dashboard1 import data
    snapshots = iter([
        pd.DataFrame({'task_id':['1','2'],'exposure_score':[.5,None]}),
        pd.DataFrame({'task_id':['1','2'],'exposure_score':[.5,.7]}),
    ])
    calls=[]
    def fake_query(sql, params):
        calls.append(params)
        return next(snapshots)
    monkeypatch.setattr(data,'query',fake_query)
    first=summarize(prepare_tasks(data.get_tasks('Neon (read only)','OCC_1')))
    second=summarize(prepare_tasks(data.get_tasks('Neon (read only)','OCC_1')))
    assert first['coverage']==.5 and first['mean']==.5
    assert second['coverage']==1 and second['mean']==pytest.approx(.6)
    assert len(calls)==2
