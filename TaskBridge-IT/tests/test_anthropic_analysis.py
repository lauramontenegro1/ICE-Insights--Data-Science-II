import pandas as pd
import pytest
from dashboard1.anthropic_analysis import attach_time_shares, weighted_summary, prioritize_tasks
from dashboard1.charts import compact_task_matrix
from dashboard1.task_explorer import selected_matrix_task


def tasks():
    return pd.DataFrame({'occupation_id':['A']*4,'task_id':['1','2','3','4'], 'exposure_score':[1,.5,0,None], 'task_description':['One','Two','Three','Four'], 'category':['Direct exposure (E1)','Tool-assisted exposure (E2)','No exposure (E0)','Unknown']})


def test_weight_join_on_both_ids():
    weights = pd.DataFrame({'occupation_id':['A','A','B'],'task_id':['1','2','3'],'time_share':[.7,.1,.2]})
    result=attach_time_shares(tasks(),weights)
    assert result.time_share.iloc[:2].tolist()==[.7,.1]
    assert result.time_share.iloc[2:].isna().all()
    s=weighted_summary(result)
    assert s['mean']==pytest.approx(.9375)
    assert s['paired_count']==2 and s['known_mass']==pytest.approx(.8)


def test_missing_exposure_not_zero():
    d=tasks().assign(time_share=[.2,.1,.1,.6])
    s=weighted_summary(d)
    assert s['mean']==pytest.approx(.625)
    assert s['paired_mass']==pytest.approx(.4)
    assert s['paired_weight_fraction']==pytest.approx(.4)


def test_no_or_zero_weights():
    assert weighted_summary(attach_time_shares(tasks()))['mean'] is None
    assert weighted_summary(tasks().assign(time_share=0))['mean'] is None


def test_duplicate_invalid_weights():
    w=pd.DataFrame({'occupation_id':['A','A'],'task_id':['1','1'],'time_share':[.2,.3]})
    with pytest.raises(ValueError): attach_time_shares(tasks(),w)
    d=attach_time_shares(tasks(),w.iloc[:1].assign(time_share=-.1))
    assert d.time_share.isna().all()


def test_priority_ranks_by_contribution():
    d=prioritize_tasks(tasks().assign(time_share=[.1,.7,.1,.1]))
    assert d.task_id.tolist()==['2','1','3','4']
    assert d.exposure_contribution.iloc[0]==pytest.approx(.35)
    assert pd.isna(d.exposure_contribution.iloc[-1])


def test_compact_matrix_all_tasks_and_select():
    d=pd.concat([tasks().assign(task_id=lambda t:t.task_id+'_'+str(i)) for i in range(13)],ignore_index=True).assign(time_share=.01)
    fig=compact_task_matrix(d)
    points=[p for trace in fig.data for p in trace.customdata]
    assert len(points)==52
    assert {p[0] for p in points}==set(d.task_id)
    assert sum(p[2]=='Unknown' for p in points)==13
    assert selected_matrix_task({'selection':{'points':[{'customdata':points[-1]}]}},set(d.task_id))==points[-1][0]


def test_web_developer_example_arithmetic():
    # Synthetic arrangement with the verified aggregate: 15 E1, 2 E2; E2 weight .0375.
    d=pd.DataFrame({'exposure_score':[1]*15+[.5]*2,'time_share':[.9625/15]*15+[.01875]*2})
    assert weighted_summary(d)['mean']==pytest.approx(.98125)
    assert d.exposure_score.mean()==pytest.approx(.9411764705882353)
