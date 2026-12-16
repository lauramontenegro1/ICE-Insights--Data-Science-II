"""Two-section employee view. OpenAI primary; ILO independent in details."""
from datetime import datetime, timezone
import streamlit as st
from .data import get_occupations, get_tasks, get_engine_outputs
from .analytics import reviewed_transformations
from .exposure_sources import openai_csv_path, read_openai_scores, combine_sources, source_view
from .anthropic_analysis import get_time_shares, attach_time_shares
from .employee_view import render_impact, render_task_evolution


from snapshot import onet
from .analytics import supported_roles


def render_dashboard1(live):
    mode = 'Neon' if live else 'Snapshot'
    from ui import intro, next_steps
    intro("01  /  AI impact & occupational transformation", "Where could AI help in my job?",
          "Choose your occupation to see which tasks AI could support. Pick one to try, then decide which skills to build or which other roles to explore.")
    try:
        if live:
            occupations = get_occupations(mode)
        else:
            local = onet()
            occupations = local.drop_duplicates('occupation_id').sort_values('title')
        if occupations.empty:
            st.info('No occupations available.')
            return
        names = occupations.set_index('occupation_id')['title'].to_dict()
        ids = list(names)
        default = next((i for i in ids if names[i].lower() in ('data scientists','data scientist')),ids[0])
        key = 'impact_' + mode
        occupation_id = st.selectbox('Current occupation' if live else 'Current occupation · O*NET',
            ids, index=ids.index(st.session_state.get(key, default)) if st.session_state.get(key, default) in ids else 0,
            format_func=names.get, key='pick_'+key)
        st.session_state[key] = occupation_id
        st.session_state[f"reviewed_{live}"] = (occupation_id, names[occupation_id])
        if live:
            st.button('Refresh data', key='d1_refresh')
            raw_tasks = get_tasks(mode, occupation_id)
        else:
            raw_tasks = local.loc[local.occupation_id == occupation_id].copy()
            weights = raw_tasks[['occupation_id','task_id','time_share']]
            raw_tasks = raw_tasks.drop(columns=['time_share','openai_exposure_score'])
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
        tasks = attach_time_shares(tasks, get_time_shares(occupation_id) if live else weights)
    except Exception:
        tasks = attach_time_shares(tasks)
        st.caption('Estimated task time shares are currently unavailable.')
    try:
        raw_changes, roles = get_engine_outputs(mode, occupation_id)
        changes = reviewed_transformations(raw_changes, tasks, False)
    except Exception:
        changes, roles = [], []
        st.caption('Reviewed task transformation records are currently unavailable.')
    render_impact(tasks, all_tasks, datetime.now(timezone.utc) if live else None)
    next_steps(live)
    render_task_evolution(tasks, f'{mode}_{occupation_id}', changes)

    with st.expander('Role evolution and emerging opportunities'):
        accepted = supported_roles(roles, changes)
        if not accepted:
            st.write('No reviewed role changes are available for this occupation.')
        for role in accepted:
            st.write('Reviewed candidate ·', role['title'])
            st.caption('Linked to reviewed transformations. Market demand has not been established.')
