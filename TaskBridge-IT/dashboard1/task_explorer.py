"""Pure helpers for the task browser and chart selection."""


def filter_task_rows(tasks, category='All', query=''):
    visible = tasks if category == 'All' else tasks.loc[tasks['category'].eq(category)]
    query = query.strip()
    if query:
        description = visible['task_description'].astype('string').str.contains(
            query, case=False, regex=False, na=False
        )
        task_id = visible['task_id'].astype('string').str.contains(
            query, case=False, regex=False, na=False
        )
        visible = visible.loc[description | task_id]
    return visible.sort_values(['exposure_score', 'task_id'], ascending=[False, True], na_position='last')


def selected_matrix_task(event, valid_ids):
    """Read a Streamlit Plotly point event without depending on trace order."""
    points = event.get('selection', {}).get('points', [])
    if not points:
        return None
    custom = points[-1].get('customdata', [])
    if not isinstance(custom, (list, tuple)) or not custom:
        return None
    task_id = str(custom[0])
    return task_id if task_id in valid_ids else None
