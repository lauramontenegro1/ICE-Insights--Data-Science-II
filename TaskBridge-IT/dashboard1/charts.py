"""Plotly presentation functions only; no database or Streamlit state."""
import plotly.express as px
import plotly.graph_objects as go
from .styles import CATEGORY_COLORS, PRIMARY, PLOT_HEIGHT, MAX_TASK_BARS, OPENAI_COLORS


def exposure_distribution_chart(distribution):
    fig = px.bar(distribution, x='Category', y='Tasks', text='Tasks',
                 color='Category', color_discrete_map=CATEGORY_COLORS,
                 category_orders={'Category': list(distribution['Category'])})
    fig.update_layout(showlegend=False, height=PLOT_HEIGHT,
                      margin=dict(l=12, r=12, t=18, b=12))
    return fig


def task_scores_chart(tasks, source="ILO"):
    scored = tasks.dropna(subset=['exposure_score']).head(MAX_TASK_BARS)
    if scored.empty:
        return None
    fig = px.bar(scored, x='exposure_score', y='task_id', orientation='h',
                 hover_data=['task_description'], range_x=[0, 1],
                 color_discrete_sequence=[PRIMARY],
                 labels={'exposure_score':f'{source} score', 'task_id':'Task ID'})
    fig.update_yaxes(autorange='reversed')
    fig.update_layout(height=max(PLOT_HEIGHT, 27 * len(scored) + 70),
                      margin=dict(l=12, r=12, t=18, b=12))
    return fig


def openai_donut_chart(distribution):
    """Show all tasks, including Unknown; legend is rendered by Streamlit."""
    labels = distribution['Category'].tolist()
    values = distribution['Tasks'].astype(int).tolist()
    total = sum(values)
    fig = go.Figure(go.Pie(
        labels=labels, values=values, hole=0.68, sort=False,
        direction='clockwise', rotation=0, showlegend=False,
        marker=dict(colors=[OPENAI_COLORS[label] for label in labels]),
        textinfo='none',
        hovertemplate='%{label}<br>%{value} tasks (%{percent})<extra></extra>',
    )) if total else go.Figure()
    fig.update_layout(
        height=280, margin=dict(l=8, r=8, t=8, b=8),
        paper_bgcolor='rgba(0,0,0,0)',
        annotations=[dict(
            text=f'<b>{total:,}</b><br><span style="font-size:14px">Total tasks</span>',
            x=0.5, y=0.5, xref='paper', yref='paper',
            showarrow=False, font=dict(size=32), align='center',
        )],
    )
    return fig


def task_exposure_matrix(tasks, source):
    """One square per linked task, including Unknown; no top-N limit."""
    from html import escape
    from textwrap import wrap
    from math import ceil
    from .exposure_sources import categories_for
    import pandas as pd

    colors = OPENAI_COLORS if source == 'OpenAI' else CATEGORY_COLORS
    categories = categories_for(source)
    columns = 14
    fig = go.Figure()
    row = 0
    total = len(tasks)
    for category in categories:
        group = tasks.loc[tasks['category'].eq(category)].sort_values(
            ['exposure_score', 'task_id'], ascending=[False, True], na_position='last'
        )
        n = len(group)
        fig.add_annotation(
            x=-0.45, y=row, xanchor='left', yanchor='middle',
            text=f'<b>{escape(category)}</b> · {n} tasks' +
                 (f' ({n / total:.1%})' if total else ''),
            showarrow=False, font=dict(size=12),
        )
        row += 1
        if not n:
            row += 0.3
            continue
        custom = []
        for task in group.itertuples(index=False):
            score = 'Unknown' if pd.isna(task.exposure_score) else f'{task.exposure_score:g}'
            description = '<br>'.join(escape(line) for line in wrap(str(task.task_description), width=58))
            custom.append([str(task.task_id), description, category, score])
        fig.add_trace(go.Scatter(
            x=[i % columns for i in range(n)],
            y=[row + i // columns for i in range(n)],
            mode='markers', name=category, customdata=custom,
            marker=dict(symbol='square', size=17, color=colors[category],
                        line=dict(width=0.8, color='#64748B') if category == 'Unknown' else dict(width=0)),
            selected=dict(marker=dict(opacity=1)),
            unselected=dict(marker=dict(opacity=0.72)),
            hovertemplate=('<b>%{customdata[1]}</b><br>Task ID: %{customdata[0]}'
                           '<br>%{customdata[2]}<br>Score: %{customdata[3]}<extra></extra>'),
        ))
        row += ceil(n / columns) + 0.55
    fig.update_xaxes(visible=False, fixedrange=True, range=[-0.7, columns - 0.3])
    fig.update_yaxes(visible=False, fixedrange=True, range=[row - 0.25, -0.65])
    fig.update_layout(
        height=max(235, int((row + 1) * 28)),
        margin=dict(l=12, r=12, t=10, b=10),
        showlegend=False, clickmode='event+select', dragmode=False,
        paper_bgcolor='rgba(0,0,0,0)', plot_bgcolor='rgba(0,0,0,0)',
        hoverlabel=dict(align='left'),
    )
    return fig


def compact_task_matrix(tasks):
    """Compact grid: one square per real task, grouped by exposure type."""
    from html import escape
    from textwrap import wrap
    from math import ceil
    from .exposure_sources import categories_for
    import pandas as pd
    categories = categories_for('OpenAI')
    ordered = tasks.assign(_order=tasks['category'].map(dict(zip(categories, range(len(categories)))))).sort_values(['_order', 'task_id'])
    n = len(ordered)
    columns = min(17, max(1, n))
    fig = go.Figure()
    for category in categories:
        positions = [i for i, label in enumerate(ordered['category']) if label == category]
        if not positions:
            continue
        custom = []
        for task in ordered.iloc[positions].itertuples(index=False):
            desc = '<br>'.join(escape(line) for line in wrap(str(task.task_description), width=58))
            score = 'Unknown' if pd.isna(task.exposure_score) else f'{task.exposure_score:g}'
            w = getattr(task, 'time_share', None)
            time = 'Unknown' if pd.isna(w) else f'{w:.2%}'
            custom.append([str(task.task_id), desc, category, score, time])
        fig.add_trace(go.Scatter(x=[i % columns for i in positions], y=[i // columns for i in positions], mode='markers', customdata=custom, name=category,
            marker=dict(symbol='square', size=16, color=OPENAI_COLORS[category], line=dict(width=.6, color='#64748B') if category == 'Unknown' else dict(width=0)),
            hovertemplate='%{customdata[1]}<br>%{customdata[2]} · score %{customdata[3]}<br>Estimated time share: %{customdata[4]}<extra></extra>',
            selected=dict(marker=dict(opacity=1)), unselected=dict(marker=dict(opacity=.8))))
    fig.update_xaxes(visible=False, fixedrange=True, range=[-.65, columns-.35])
    fig.update_yaxes(visible=False, fixedrange=True, range=[max(1,ceil(n/columns))-.5,-.5])
    fig.update_layout(height=max(65, ceil(n/columns)*31+24), margin=dict(l=8,r=8,t=8,b=8), showlegend=False, clickmode='event+select', dragmode=False, paper_bgcolor='rgba(0,0,0,0)', plot_bgcolor='rgba(0,0,0,0)')
    return fig
