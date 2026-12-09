"""Reusable UI sections. Change card layout, copy and widgets here for Figma."""
import pandas as pd
import streamlit as st
from .analytics import summarize
from .charts import exposure_distribution_chart, openai_donut_chart, task_exposure_matrix
from .task_explorer import filter_task_rows, selected_matrix_task
from .exposure_sources import categories_for, OPENAI_CATEGORY_MAP
from .styles import OPENAI_COLORS


def render_openai_breakdown(tasks, summary):
    """Employee-facing OpenAI Beta exposure breakdown."""
    st.subheader('AI Exposure Breakdown')
    st.caption('OpenAI | Beta exposure assessment')
    counts = tasks['category'].value_counts().reindex(
        categories_for('OpenAI'), fill_value=0
    )
    dist = counts.rename_axis('Category').reset_index(name='Tasks')
    total = summary['total']
    chart_col, legend_col = st.columns([1.15, 1])
    with chart_col:
        st.plotly_chart(openai_donut_chart(dist), width='stretch',
                        key='d1_openai_donut', config={'displayModeBar': False})
    with legend_col:
        for label, count in counts.items():
            share = f'{count / total:.1%}' if total else 'N/A'
            st.markdown(
                f'<div style="margin: 8px 0 13px 0; font-size: 0.9rem;">'
                f'<span style="color:{OPENAI_COLORS[label]};">&#9679;</span> '
                f'{label}<br><b>{share}</b> '
                f'<span style="opacity:0.65;">({count} tasks)</span></div>',
                unsafe_allow_html=True,
            )
    st.divider()
    a, b = st.columns(2)
    a.metric('Score coverage', 'N/A' if summary['coverage'] is None
             else f"{summary['coverage']:.1%}")
    b.metric('Beta - Scored tasks only', 'N/A' if summary['mean'] is None
             else f"{summary['mean']:.1%}")
    st.caption('Slice percentages include all linked tasks, including Unknown. '
               'Beta is an unweighted mean of valid scores (0, 0.5, 1), '
               'expressed on a 0-100% scale; it is not a probability.')
    st.markdown('**Understanding the exposure labels**')
    st.markdown(
        '- **E1 - Direct exposure (1):** An LLM alone may reduce task completion '
        'time by at least 50% while maintaining quality.\n'
        '- **E2 - Tool-assisted exposure (0.5):** Additional LLM-powered software '
        'may be needed to achieve that level of time saving.\n'
        '- **E0 - No exposure (0):** The task does not meet the study\'s '
        'exposure criterion. This does not mean AI has no possible impact.\n'
        '- **Unknown:** No valid score is available.'
    )
    st.caption('Potential task-level exposure, not observed AI adoption, '
               'automation probability or job-loss risk. '
               'Categories follow the Beta encoding in the team\'s dataset.')
    st.markdown('[Research: GPTs are GPTs](https://arxiv.org/abs/2303.10130)')


def render_overview(tasks, source, all_tasks):
    st.header('1. Current Occupational AI Exposure')
    s = summarize(tasks)
    if source == 'OpenAI':
        render_openai_breakdown(tasks, s)
    else:
        a,b = st.columns(2)
        c,d = st.columns(2)
        a.metric(f'Mean {source} score', 'N/A' if s['mean'] is None else f"{s['mean']:.3f}")
        b.metric(f'{source} coverage', 'N/A' if s['coverage'] is None else f"{s['coverage']:.1%}")
        c.metric('Total tasks', s['total'])
        d.metric('Unknown scores', s['unknown'])
        st.caption('Unweighted mean across scored tasks only. This is potential exposure, not a job-loss probability or observed adoption.')
        st.caption('TaskBridge provisional task-level display bands: Low < 0.40; Moderate 0.40–<0.60; High ≥ 0.60. Not official ILO occupational grades. Mapping review status is unavailable.')
        counts = tasks['category'].value_counts().reindex(categories_for(source), fill_value=0)
        dist = counts.rename_axis('Category').reset_index(name='Tasks')
        st.plotly_chart(exposure_distribution_chart(dist), width='stretch', key='d1_distribution')
        st.caption('Counts use all linked tasks, including Unknown.')
    if s['scored'] == 0:
        st.warning(f'No usable {source} scores are available.')
    elif s['unknown']:
        st.warning(f"Only {s['scored']} of {s['total']} tasks have a usable score. Interpret the mean cautiously.")
    with st.expander('Compare source coverage', expanded=True):
        rows = []
        for name in ('ILO','OpenAI'):
            d = summarize(all_tasks.rename(columns={f'{name.lower()}_exposure_score':'exposure_score'}))
            rows.append({'Source':name, 'Scored tasks':d['scored'], 'Unknown':d['unknown'], 'Coverage': 'N/A' if d['coverage'] is None else f"{d['coverage']:.1%}"})
        st.dataframe(pd.DataFrame(rows), hide_index=True, width='stretch')
        st.caption('Different research methodologies. Scores are not averaged or used to fill missing values in the other source.')


def render_task_exposure(tasks, context_key, source):
    st.header('2. Task-level AI Exposure')
    st.subheader('Task Exposure Matrix')
    st.caption(f'{len(tasks):,} tasks | {source} assessment | Each square represents one task. '
               'Hover for details or click a square to inspect the task.')

    chart_key = f'd1_matrix_{context_key}'
    filter_key = f'd1_filter_{context_key}'
    search_key = f'd1_search_{context_key}'
    detail_key = f'd1_task_detail_{context_key}'
    # Separate persistent selection from the selectbox widget state. Its options
    # change when the user filters, or when upstream data is refreshed.
    selection_key = f'd1_selected_task_{context_key}'
    valid_ids = set(tasks['task_id'].astype(str))

    def on_matrix_select():
        event = st.session_state.get(chart_key, {})
        task_id = selected_matrix_task(event, valid_ids)
        if task_id is not None:
            # The matrix always shows all tasks, even when the list is filtered.
            # Clear the filters so the selected task can always be inspected.
            st.session_state[filter_key] = 'All'
            st.session_state[search_key] = ''
            st.session_state[selection_key] = task_id
            st.session_state[detail_key] = task_id

    st.plotly_chart(
        task_exposure_matrix(tasks, source), width='stretch', key=chart_key,
        on_select=on_matrix_select, selection_mode='points',
        config={'displayModeBar': False, 'scrollZoom': False},
    )
    st.caption('All linked tasks are shown, including those without a valid score. '
               'The filters below affect the task list, not the matrix.')

    st.subheader('Explore your tasks')
    category = st.selectbox('Filter by exposure category', ['All'] + categories_for(source), key=filter_key)
    query = st.text_input('Search tasks', placeholder='Search descriptions or task IDs...', key=search_key)
    visible = filter_task_rows(tasks, category, query)
    st.caption(f'Showing {len(visible):,} of {len(tasks):,} tasks')
    if visible.empty:
        st.info('No tasks match the filter or search. Try another category or search term.')
        return None

    # Full task descriptions are available in the table and the task selector.
    st.dataframe(visible[['task_description', 'category', 'exposure_score', 'task_id']].rename(
        columns={'task_description':'Task', 'category':'Exposure type' if source == 'OpenAI' else 'Display category',
                 'exposure_score':f'{source} score', 'task_id':'Task ID'}),
        hide_index=True, width='stretch', height=min(460, 38 + 35 * len(visible)),
        column_config={'Task': st.column_config.TextColumn('Task', width='large')})

    descriptions = {str(r.task_id): r.task_description for r in visible.itertuples(index=False)}
    options = list(descriptions)
    preferred = st.session_state.get(selection_key)
    if preferred not in descriptions:
        preferred = options[0]
    # Set before the widget is instantiated to avoid stale selections after filtering.
    if st.session_state.get(detail_key) != preferred:
        st.session_state[detail_key] = preferred

    def on_task_change():
        st.session_state[selection_key] = st.session_state[detail_key]

    task_id = st.selectbox('Inspect a task', options,
                          format_func=lambda i: f'{descriptions[i]} ({i})',
                          key=detail_key, on_change=on_task_change)
    st.session_state[selection_key] = task_id
    return visible.loc[visible['task_id'].astype(str).eq(task_id)].iloc[0]


def render_transformations(selected, changes):
    # 3. Original vs transformed task.
    st.header('3. Original vs. Transformed Tasks')
    linked = [] if selected is None else [x for x in changes if x['task_id']==selected['task_id']]
    if selected is not None:
        st.markdown('**Original task**')
        st.write(selected['task_description'])
        if not linked:
            st.info('No reviewed transformation is available for this task. This does not mean the task will not change.')
        for change in linked:
            st.markdown('**Potential transformed task**')
            st.write(change['transformed_task'])
            st.caption(change.get('transformation_type','Unspecified'))
    return linked


def render_evidence(selected, linked):
    # 4. Evidence: keep exposure/matching and observed transformation separate.
    st.header('4. Supporting Evidence')
    if selected is not None:
        with st.expander('ILO mapping record', expanded=True):
            st.write('Source task ID:', selected['source_task_id'] if pd.notna(selected['source_task_id']) else 'N/A')
            st.write('Matched ILO task:', selected['ilo_task_description'] if pd.notna(selected['ilo_task_description']) else 'Not available')
            v = selected['ilo_exposure_score']
            st.write('Exposure score:', f'{v:.3f}' if pd.notna(v) else 'Unknown')
            m = selected['semantic_similarity']
            st.write('Semantic match score:', f'{m:.3f}' if pd.notna(m) else 'Not available')
            st.caption('Semantic similarity measures textual relatedness; it is not AI exposure or evidence of actual task change. Review status and ILO original identifier are not available in the current table.')
        with st.expander('OpenAI mapping record', expanded=True):
            st.write('O*NET source task ID:', selected['source_task_id'] if pd.notna(selected['source_task_id']) else 'N/A')
            v = selected['openai_exposure_score']
            st.write('OpenAI Beta score:', f'{v:g}' if pd.notna(v) else 'Unknown')
            st.write('Exposure type:', OPENAI_CATEGORY_MAP.get(v, 'Unknown') if pd.notna(v) else 'Unknown')
            st.caption('Exact O*NET task ID lookup in the team’s ONET_task_ai_exposure.csv. Exposure is not evidence that a specific transformation has occurred.')
            st.markdown('[Original research repository](https://github.com/openai/GPTs-are-GPTs)')
        for change in linked:
            with st.expander('Task transformation evidence: '+change.get('source_title','Unknown source')):
                for label,key in [('Publication date','source_date'),('Original evidence','original_statement'),('Evidence status','evidence_status'),('Review status','review_status')]:
                    st.write(label+':',change.get(key) or 'Not available')
                url = change.get('source_url','')
                if isinstance(url,str) and url.startswith(('https://','http://')):
                    st.link_button('Open evidence source',url)


def render_careers(roles, changes, demo, context_key):
    # 4. Role exploration; personalization and learning are Dashboard 2's job.
    st.header('4. Emerging Career Opportunities')
    if not roles:
        st.info('No reviewed emerging roles are available yet. Waiting for Engine 4/5 outputs.')
    for role in roles:
        with st.expander(role['title'], expanded=True):
            st.caption(role.get('role_type','Role candidate')+' | '+role.get('review_status','Unknown'))
            st.write(role.get('description',''))
            st.write('Related task changes:',[x['transformed_task'] for x in changes if x.get('transformation_id') in role.get('transformation_ids',[])])
            st.write('Potential skills to explore:',', '.join(role.get('required_skills',[])) or 'Not available')
            if st.button('Explore this pathway in Dashboard 2',key=f"d1_role_{context_key}_{role['role_id']}"):
                st.session_state['selected_target_role_id'] = role['role_id']
                st.session_state['selected_target_role_title'] = role['title']
                st.session_state['selected_target_data_kind'] = 'demo' if demo else 'real'
                st.success('Pathway selected. Dashboard 2 can read this selection after team integration.')
    st.caption('Career exploration only. The page does not determine employee performance, salary, promotion or dismissal.')
