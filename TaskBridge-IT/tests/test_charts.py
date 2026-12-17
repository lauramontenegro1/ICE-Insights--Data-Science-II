import pandas as pd
from dashboard1.charts import exposure_distribution_chart, task_scores_chart
from dashboard1.styles import CATEGORY_COLORS


def test_distribution_preserves_unknown():
    data=pd.DataFrame({'Category':['Scored (unclassified)','Unknown'],'Tasks':[7,28]})
    fig=exposure_distribution_chart(data)
    counts={trace.name:int(trace.y[0]) for trace in fig.data}
    assert counts=={'Scored (unclassified)':7,'Unknown':28}
    assert fig.data[1].marker.color==CATEGORY_COLORS['Unknown']


def test_task_chart_excludes_unscored_without_zero_imputation():
    data=pd.DataFrame({'task_id':['T1','T2'],'task_description':['One','Two'],'exposure_score':[.53,None]})
    fig=task_scores_chart(data)
    assert list(fig.data[0].x)==[.53]
    assert task_scores_chart(data.assign(exposure_score=None)) is None


def test_openai_donut_uses_all_tasks_and_source_specific_colors():
    from dashboard1.charts import openai_donut_chart
    from dashboard1.exposure_sources import OPENAI_CATEGORIES
    from dashboard1.styles import OPENAI_COLORS
    dist = pd.DataFrame({'Category': OPENAI_CATEGORIES, 'Tasks': [5, 25, 3, 0]})
    fig = openai_donut_chart(dist)
    assert list(fig.data[0].values) == [5, 25, 3, 0]
    assert list(fig.data[0].marker.colors) == [OPENAI_COLORS[c] for c in OPENAI_CATEGORIES]
    assert '33' in fig.layout.annotations[0].text
    assert fig.data[0].hole == 0.68
    assert fig.data[0].sort is False
    assert '0' in openai_donut_chart(dist.assign(Tasks=0)).layout.annotations[0].text


def test_openai_donut_keeps_unknown_tasks():
    from dashboard1.charts import openai_donut_chart
    from dashboard1.exposure_sources import OPENAI_CATEGORIES
    dist = pd.DataFrame({'Category': OPENAI_CATEGORIES, 'Tasks': [0, 0, 0, 9]})
    fig = openai_donut_chart(dist)
    assert list(fig.data[0].values) == [0, 0, 0, 9]
