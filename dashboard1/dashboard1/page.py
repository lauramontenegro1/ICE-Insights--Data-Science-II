"""Two-section employee view. OpenAI primary; ILO independent in details."""
from datetime import datetime, timezone
import streamlit as st
from .data import get_occupations, get_tasks, get_engine_outputs
from .analytics import reviewed_transformations
from .exposure_sources import openai_csv_path, read_openai_scores, combine_sources, source_view
from .anthropic_analysis import get_time_shares, attach_time_shares
from .employee_view import render_impact, render_task_evolution


def render_dashboard1(mode='Neon (read only)', occupation_id=None):
    mode = 'Neon (read only)'
    st.title('AI Impact & Occupational Transformation')
    st.caption('Understand your occupation and explore how your tasks may evolve.')
    st.button('Refresh data', key='d1_refresh')
    try:
        occupations = get_occupations(mode)
        if occupations.empty:
            st.info('No occupations available.')
            return
        names = occupations.set_index('occupation_id')['title'].to_dict()
        if occupation_id is None:
            occupation_id = st.selectbox('Your current occupation', list(names), format_func=lambda i: names[i], key='d1_live_occupation')
        elif occupation_id not in names:
            st.warning('Current occupation is not available in the occupational database.')
            return
        st.subheader(names[occupation_id])
        raw_tasks = get_tasks(mode, occupation_id)
    except Exception as exc:
        st.error(f'Could not load occupational data ({type(exc).__name__}). Check database configuration.')
        return
    if raw_tasks.empty:
        st.info('No linked tasks are available for this occupation.')
        return
    openai_scores = None
    try:
        openai_scores = read_openai_scores(openai_csv_path())
    except Exception:
        st.warning('OpenAI scores are unavailable. Tasks remain visible; complementary ILO scores are available in assessment details.')
    try:
        all_tasks = combine_sources(raw_tasks, openai_scores)
        tasks = source_view(all_tasks, 'OpenAI')
    except Exception as exc:
        st.error(f'Task data could not be validated ({type(exc).__name__}).')
        return
    try:
        tasks = attach_time_shares(tasks, get_time_shares(occupation_id))
    except Exception:
        tasks = attach_time_shares(tasks)
        st.caption('Estimated task time shares are currently unavailable.')
    try:
        raw_changes, _ = get_engine_outputs(mode, occupation_id)
        changes = reviewed_transformations(raw_changes, tasks, False)
    except Exception:
        changes = []
        st.caption('Reviewed task transformation records are currently unavailable.')
    render_impact(tasks, all_tasks, datetime.now(timezone.utc))
    render_task_evolution(tasks, f'live_{occupation_id}', changes)
