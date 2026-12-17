"""Compact employee-facing sections, without synthetic transformations."""
import pandas as pd
import streamlit as st
from .analytics import summarize
from .anthropic_analysis import weighted_summary, prioritize_tasks
from .charts import openai_donut_chart, compact_task_matrix
from .exposure_sources import categories_for, source_view
from .styles import OPENAI_COLORS
from .task_explorer import selected_matrix_task, filter_task_rows


def fmt(value, pattern='.3f'):
    return 'N/A' if pd.isna(value) else format(value, pattern)


def task_summary(counts, scored, total):
    direct, tools = int(counts.iloc[0]), int(counts.iloc[1])
    if not scored:
        return "We do not have enough evidence to assess AI assistance for this role. Browse the original tasks below."
    if direct + tools == 0:
        return f"None of the {scored} assessed tasks met the study’s threshold for AI assistance. Smaller benefits are still possible."
    parts = []
    if direct:
        parts.append(f"A language model alone could help with {direct} of the {scored} assessed tasks.")
    if tools:
        parts.append(f"For {tools} more, you may need AI built into other software." if direct else
                     f"AI built into other software could help with {tools} of the {scored} assessed tasks.")
    if total > scored:
        parts.append(f"Unassessed tasks: {total - scored}.")
    return " ".join(parts)


def render_impact(tasks, all_tasks, queried_at):

    s = summarize(tasks)
    w = weighted_summary(tasks)
    counts = tasks['category'].value_counts().reindex(categories_for('OpenAI'), fill_value=0)
    with st.container(key="takeaway"):
        st.markdown("**Where could AI help?**")
        st.write(task_summary(counts, s["scored"], s["total"]))
        ranked = prioritize_tasks(tasks)
        candidates = ranked[ranked.exposure_contribution.gt(0)]
        if not candidates.empty:
            first = candidates.iloc[0]
            st.markdown("**A task to try first**")
            st.write(first.task_description)
            st.caption(f"This task accounts for an estimated {first.time_share:.1%} of the role’s time. It ranks first when we combine time share with potential AI assistance among tasks with both values.")
            st.write("Try a small example with non-sensitive data. Compare the result with your usual work and check for errors before relying on it.")
        elif s["scored"] and int(counts.iloc[:2].sum()):
            st.write("Time estimates are insufficient to rank tasks. Choose a familiar task in the matrix and check how AI might help.")
        st.caption("Exposure does not tell you how much time you will save or whether your job will disappear.")
    st.header("AI exposure across tasks")
    st.caption("Both indices run from 0 to 1. The first treats each scored task equally. The second gives more weight to tasks that take longer.")
    dist = counts.rename_axis('Category').reset_index(name='Tasks')
    a,b = st.columns(2)
    a.metric('Average AI exposure index', fmt(s['mean']))
    b.metric('Time-weighted exposure index', fmt(w['mean']))
    a,b = st.columns([1.15, 1])
    with a:
        st.plotly_chart(openai_donut_chart(dist), width='stretch', key='d1_openai_donut', config={'displayModeBar':False})
    with b:
        for label, count in counts.items():
            st.markdown(f'<div style="margin:8px 0 12px;font-size:.95rem"><span style="color:{OPENAI_COLORS[label]}">&#9679;</span> {label}<br><b>{count/s["total"]:.1%}</b></div>', unsafe_allow_html=True)
    if s['unknown']:
        st.warning(f'Score coverage: {s["scored"]}/{s["total"]} tasks. Missing scores are not zero.')
    if w['mean'] is None:
        st.caption('Time-weighted exposure is unavailable because no positive paired time weight is available.')
    elif w['paired_count'] < s['total'] or not .99 <= w['known_mass'] <= 1.01:
        st.caption(f'Time-weighted estimate uses {w["paired_count"]}/{s["total"]} tasks; paired estimated time-share sum: {w["paired_mass"]:.1%}. Interpret partial coverage cautiously.')
    with st.expander('About this assessment'):
        st.caption("Offline occupations come directly from O*NET. Neon uses project task mappings, so the results may differ.")
        st.markdown('**Understanding the labels**\n\n'
            '- **E1 — Direct exposure (1):** An LLM alone may reduce task completion time by at least 50% while maintaining quality.\n'
            '- **E2 — Tool-assisted exposure (0.5):** Additional LLM-powered software may be needed to achieve that level of time saving.\n'
            '- **E0 — No exposure (0):** The task does not meet the study criterion; this does not exclude other AI effects.\n'
            '- **Unknown:** No valid score is available.')
        st.markdown('**How the indices are calculated**')
        st.write('Average: mean of valid OpenAI Beta scores. Time-weighted: sum of score × estimated time share divided by the sum of time shares for tasks with both values. Missing values are excluded, not imputed. Time shares are model estimates, not personal time records.')
        ilo = summarize(source_view(all_tasks, 'ILO'))
        st.dataframe(pd.DataFrame([
            {'Source':'OpenAI Beta', 'Available tasks':f'{s["scored"]}/{s["total"]}', 'Coverage':fmt(s['coverage'], '.1%')},
            {'Source':'Anthropic estimated time share', 'Available tasks':f'{w["weight_count"]}/{w["total"]}', 'Coverage':fmt(w['weight_count']/w['total'] if w['total'] else None,'.1%')},
            {'Source':'ILO (independent)', 'Available tasks':f'{ilo["scored"]}/{ilo["total"]}', 'Coverage':fmt(ilo['coverage'],'.1%')},
        ]), hide_index=True, width='stretch')
        if w['weight_count']:
            st.caption(f'Known estimated time-share sum: {w["known_mass"]:.2%}; paired sum: {w["paired_mass"]:.2%}; paired share of known weight: {fmt(w["paired_weight_fraction"], ".1%")}. Rounded source weights may sum slightly above or below 100%.')
        st.write(f'Complementary ILO mean: {fmt(ilo["mean"])} ({ilo["scored"]}/{ilo["total"]} tasks).')
        if ilo['scored'] < ilo['total']:
            st.caption('ILO coverage is incomplete. Scores are independent, and mapping quality is not established by score availability.')
        st.markdown('[OpenAI research](https://arxiv.org/abs/2303.10130) · [Anthropic robotics research](https://www.anthropic.com/research/what-work-can-robots-do)')
        st.caption('Neon · '+queried_at.strftime('%Y-%m-%d %H:%M UTC') if queried_at else 'O*NET snapshot · ONET_task_ai_exposure.csv · ILO links unavailable offline.')


def render_task_evolution(tasks, context, changes):
    st.header('How your tasks may evolve')
    st.caption('Select a square or a priority task to inspect the work, its time share and any reviewed changes.')
    ranked = prioritize_tasks(tasks)
    valid_ids = set(ranked['task_id'].astype(str))
    selected_key = f'd1_evolve_selected_{context}'
    picker_key = f'd1_evolve_picker_{context}'
    chart_key = f'd1_evolve_matrix_{context}'
    search_key = f'd1_evolve_search_{context}'
    filter_key = f'd1_evolve_filter_{context}'
    def select_task(task_id):
        if task_id in valid_ids:
            st.session_state[selected_key] = task_id
            st.session_state[picker_key] = task_id
            st.session_state[search_key] = ''
            st.session_state[filter_key] = 'All'
    def on_matrix():
        task_id = selected_matrix_task(st.session_state.get(chart_key, {}), valid_ids)
        if task_id:
            select_task(task_id)
    with st.container(border=True):
        st.markdown(f'**Your task overview** · {len(tasks)} tasks')
        st.plotly_chart(compact_task_matrix(tasks), width='stretch', key=chart_key, on_select=on_matrix, selection_mode='points', config={'displayModeBar':False, 'scrollZoom':False})
        st.caption('Each square represents one task. Hover or click to inspect; colours match the overview above.')
    st.markdown('**Priority tasks to explore**')
    priority = ranked.loc[ranked['exposure_contribution'].gt(0)].head(3)
    if priority.empty:
        st.caption('No positive exposure contributions can be calculated from the available scores and time weights.')
    for t in priority.itertuples(index=False):
        with st.container(border=True):
            a,b = st.columns([4,1])
            description = str(t.task_description)
            short = description if len(description) <= 125 else description[:122].rsplit(' ',1)[0]+'…'
            a.button(short, key=f'd1_priority_{context}_{t.task_id}', help=description, width='stretch', on_click=select_task, args=(str(t.task_id),))
            a.caption(t.category)
            b.caption('Time share')
            b.write(fmt(t.time_share,'.1%'))
    if not priority.empty:
        st.caption('Ordered by estimated time share × OpenAI score, not by job-loss risk.')
    # Keep search accessible but avoid showing a second large task table.
    with st.expander('Find a task'):
        cat = st.selectbox('Exposure type', ['All']+categories_for('OpenAI'), key=filter_key)
        search = st.text_input('Search tasks', placeholder='Task description or ID', key=search_key)
    visible = filter_task_rows(ranked, cat, search)
    if visible.empty:
        st.info('No tasks match your search. Clear the filters to continue.')
        return
    names = {str(r.task_id):str(r.task_description) for r in visible.itertuples(index=False)}
    preferred = st.session_state.get(selected_key)
    if preferred not in names:
        preferred = next((str(i) for i in ranked['task_id'] if str(i) in names), next(iter(names)))
    if st.session_state.get(picker_key) != preferred:
        st.session_state[picker_key] = preferred
    def on_picker():
        st.session_state[selected_key] = st.session_state[picker_key]
    task_id = st.selectbox('Inspect a task', list(names), format_func=names.get, key=picker_key, on_change=on_picker)
    st.session_state[selected_key] = task_id
    selected = visible.loc[visible['task_id'].astype(str).eq(task_id)].iloc[0]
    st.divider()
    st.caption('Selected task')
    st.markdown('**Original task**')
    st.write(selected['task_description'])
    a,b = st.columns(2)
    a.caption('AI exposure type')
    a.write(selected['category'])
    b.metric('Estimated time share', fmt(selected['time_share'], '.2%'))
    linked = [x for x in changes if str(x.get('task_id')) == task_id]
    if not linked:
        st.info('No reviewed future-task description is available yet. This does not mean the task will not change.')
    for change in linked:
        with st.container(border=True):
            st.caption('Potential future task · Reviewed')
            st.write(change['transformed_task'])
            a,b = st.columns(2)
            for col, label, key in [(a,'AI can assist with','ai_responsibilities'),(b,'Your responsibilities','human_responsibilities')]:
                values = change.get(key)
                if values:
                    col.markdown(f'**{label}**')
                    for v in values if isinstance(values,list) else [values]:
                        col.write(v)
            skills = change.get('required_skills') or change.get('new_skills')
            if skills:
                st.markdown('**Skills to develop**')
                st.write(', '.join(map(str,skills)) if isinstance(skills,list) else str(skills))
    with st.expander('Research sources and validation'):
        st.write('Task ID:', task_id, '· O*NET source ID:', str(selected.get('source_task_id','N/A')))
        st.write('OpenAI Beta:', fmt(selected['exposure_score']), '· ILO:', fmt(selected.get('ilo_exposure_score')))
        st.caption('Anthropic estimated time share is not an exposure score. Exposure alone does not establish a specific task transformation.')
        for change in linked:
            st.write('Evidence:', change.get('source_title'), '·', change.get('review_status'))
            st.write(change.get('original_statement',''))
            url = change.get('source_url','')
            if isinstance(url,str) and url.startswith(('https://','http://')):
                st.markdown(f'[Research source]({url})')
