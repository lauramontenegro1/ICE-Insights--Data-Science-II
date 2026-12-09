import pandas as pd
import pytest
from dashboard1.charts import task_exposure_matrix
from dashboard1.exposure_sources import categories_for
from dashboard1.task_explorer import filter_task_rows, selected_matrix_task


def tasks_for(source, n=67):
    categories = categories_for(source)
    return pd.DataFrame({'task_id': [f'T{i:03}' for i in range(n)],
                         'task_description': [f'Task {i} [example]' for i in range(n)],
                         'category': [categories[i % 4] for i in range(n)],
                         'exposure_score': [[1, .5, 0, None][i % 4] for i in range(n)]})


@pytest.mark.parametrize('source', ['ILO', 'OpenAI'])
def test_matrix_includes_every_task_and_unknown(source):
    tasks = tasks_for(source)
    fig = task_exposure_matrix(tasks, source)
    points = [p for trace in fig.data for p in trace.customdata]
    assert len(points) == len(tasks)
    assert {p[0] for p in points} == set(tasks.task_id)
    assert sum(p[2] == 'Unknown' for p in points) == 16
    assert all(p[3] == 'Unknown' for p in points if p[2] == 'Unknown')
    assert len(fig.layout.annotations) == 4
    assert all(len(set(zip(trace.x, trace.y))) == len(trace.x) for trace in fig.data)


def test_all_unknown_and_empty_matrix():
    tasks = tasks_for('OpenAI', 23).assign(category='Unknown', exposure_score=None)
    fig = task_exposure_matrix(tasks, 'OpenAI')
    assert len(fig.data) == 1 and len(fig.data[0].x) == 23
    assert len(task_exposure_matrix(tasks.iloc[:0], 'OpenAI').data) == 0


def test_search_is_literal_and_case_insensitive():
    tasks = tasks_for('OpenAI')
    assert len(filter_task_rows(tasks, query='[EXAMPLE]')) == len(tasks)
    assert filter_task_rows(tasks, query='t002').task_id.tolist() == ['T002']
    assert len(filter_task_rows(tasks, category='Unknown', query='[')) == 16
    assert filter_task_rows(tasks, query='not found').empty


def test_matrix_selection_uses_stable_task_id():
    event = {'selection': {'points': [{'customdata': ['T004', 'description', 'Unknown', 'Unknown']}]}}
    assert selected_matrix_task(event, {'T004', 'T005'}) == 'T004'
    assert selected_matrix_task(event, {'T005'}) is None
    assert selected_matrix_task({}, {'T004'}) is None
    assert selected_matrix_task({'selection': {'points': [{}]}}, {'T004'}) is None
