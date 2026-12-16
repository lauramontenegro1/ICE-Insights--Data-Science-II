"""Dashboard 2 · Learning Path.

Five sections: required new skills, personalised learning path, recommended
courses, learning progress, optional job vacancies.

For integration with the team app, call
    render_dashboard2(occupation_id=..., target_occupation_id=..., ratings=...)
with values from the employee profile. Without them, the page asks for the
occupations and lets the employee rate their skills here.
"""
import pandas as pd
import plotly.express as px
import streamlit as st

from . import analytics as A
from . import courses as C
from . import data as D
from . import jobs as J
from .styles import PRIMARY, STATUS_COLORS, STAGE_COLORS


# ---------------------------------------------------------------- helpers
def _occupation_picker(occupations, label, key, default=None):
    names = occupations.set_index("occupation_id")["title"].to_dict()
    ids = list(names)
    index = ids.index(default) if default in ids else 0
    # titles can repeat, so the ID is shown too
    return st.selectbox(label, ids, index=index, key=key,
                        format_func=lambda i: f"{names[i]}  ({i})")


def _ratings_editor(gap_input, current_ids, target_id):
    """Let the employee confirm or correct their 0-4 rating per skill."""
    state_key = f"d2_ratings::{target_id}"
    if state_key not in st.session_state:
        st.session_state[state_key] = A.default_ratings(gap_input, current_ids)
    ratings = st.session_state[state_key]

    with st.expander("Rate your skills for this role (0–4)", expanded=False):
        st.caption("Pre-filled guess: 3 for skills your current occupation also "
                   "needs, 0 for the rest. Correct them so the plan fits you. "
                   "Later these ratings will come from the employee profile form.")
        st.caption(" · ".join(A.RATING_LABELS.values()))
        table = gap_input[["skill_id", "skill", "relation_type"]].copy()
        table["rating"] = table["skill_id"].map(ratings)
        edited = st.data_editor(
            table, hide_index=True, width="stretch", key=f"d2_editor::{target_id}",
            disabled=["skill_id", "skill", "relation_type"],
            column_config={
                "skill_id": None,
                "skill": "Skill",
                "relation_type": "Essential / optional",
                "rating": st.column_config.NumberColumn(
                    "Your rating", min_value=0, max_value=4, step=1),
            })
        st.session_state[state_key] = dict(zip(edited["skill_id"],
                                               edited["rating"].fillna(0).astype(int)))
    return st.session_state[state_key]


def _pct(value):
    return "N/A" if value is None else f"{value:.0%}"


# ---------------------------------------------------------------- sections
def render_required_skills(gap, target_title, hidden=frozenset()):
    st.header("1. Required New Skills")
    st.caption(f"What {target_title} needs that you do not have yet "
               "(rating 0–2), ordered by priority.")
    ready = A.readiness(gap)
    needed = A.required_new_skills(gap)
    a, b, c, d = st.columns(4)
    a.metric("Essential skills covered", _pct(ready["essential"]))
    b.metric("New skills", int((gap["status"] == "New skill").sum()))
    c.metric("Develop further", int((gap["status"] == "Develop further").sum()))
    d.metric("Already covered", int((gap["rating"] >= 3).sum()))

    # Overview: essential and optional skills, split by how much training they need
    overview = (gap.assign(kind=gap["relation_type"].str.capitalize())
                   .groupby(["kind", "status"]).size().reset_index(name="skills"))
    fig = px.bar(overview, x="skills", y="kind", color="status", orientation="h",
                 color_discrete_map=STATUS_COLORS, height=190, text="skills",
                 category_orders={"status": list(STATUS_COLORS),
                                  "kind": ["Essential", "Optional"]},
                 labels={"skills": "Number of skills", "kind": "", "status": ""})
    fig.update_layout(margin=dict(l=0, r=10, t=10, b=0), legend_orientation="h",
                      legend_y=-0.35)
    st.plotly_chart(fig, width="stretch", config={"displayModeBar": False},
                    key="d2_gap_overview")

    if needed.empty:
        st.success("You already cover every skill of this role.")
        return
    columns = ["skill", "relation_type", "skill_type", "rating", "status", "priority"]
    labels = {"skill": "Skill", "relation_type": "Essential / optional",
              "skill_type": "Type", "rating": "Your rating",
              "status": "Status", "priority": "Priority"}
    focus = needed[~needed["skill_id"].isin(hidden)]
    st.dataframe(focus[columns], hide_index=True, width="stretch", column_config=labels)
    other = needed[needed["skill_id"].isin(hidden)]
    if not other.empty:
        with st.expander(f"Other optional skills, not used in {target_title}'s "
                         f"tasks ({len(other)})"):
            st.caption("Optional in ESCO and not linked to any task of this role, "
                       "so they are left out of the path. Switch on "
                       "\"Include all optional skills\" to add them.")
            st.dataframe(other[columns], hide_index=True, width="stretch",
                         column_config=labels)
    with st.expander("How is priority calculated?"):
        st.markdown(
            "**priority = (3 × essential + 1 × optional + 2 × demand) × (4 − rating) / 4**\n\n"
            "- *essential / optional*: from ESCO (1 or 0)\n"
            "- *demand*: share of job ads mentioning the skill; **0 until job-ad data is connected**\n"
            "- *(4 − rating) / 4*: size of your gap (1 = no knowledge, 0 = already strong)\n\n"
            "So an essential skill you don't know scores 3.0; an optional skill "
            "you know at level 2 scores 0.5.")
    covered = gap[gap["rating"] >= 3]
    if not covered.empty:
        with st.expander(f"Skills you can transfer ({len(covered)})"):
            st.dataframe(covered[["skill", "relation_type", "rating", "status"]],
                         hide_index=True, width="stretch")


def render_learning_path(path, tasks_by_skill, task_table_present=True):
    st.header("2. Personalised Learning Path")
    st.caption("Learn essential concepts first, then apply them, then add optional skills.")
    if path.empty:
        st.info("No learning steps needed for this role.")
        return
    for stage_no, stage_name in A.STAGES.items():
        rows = path[path["stage"] == stage_no]
        if rows.empty:
            continue
        first = stage_no == path["stage"].min()
        with st.expander(f"{stage_name} · {len(rows)} skills", expanded=first):
            for _, r in rows.iterrows():
                st.markdown(f"**{r['step']}. {r['skill']}** — {r['status'].lower()}, "
                            f"priority {r['priority']}")
                details = []
                if isinstance(r["description"], str) and r["description"]:
                    details.append(r["description"][:220] +
                                   ("…" if len(r["description"]) > 220 else ""))
                tasks = tasks_by_skill.get(r["skill_id"], [])
                if tasks:
                    details.append("Used in tasks such as: " + "; ".join(tasks[:2]))
                if details:
                    st.caption("  \n".join(details))
    if not tasks_by_skill:
        st.caption("No task examples: this occupation has no linked tasks with skill links."
                   if task_table_present else
                   "Task examples appear once the task_skills table is in this branch.")


def render_courses(path):
    st.header("3. Recommended Courses")
    if path.empty:
        st.info("No courses needed.")
        return
    path_cat = C.catalogue_path()
    if path_cat and path_cat.exists():
        try:
            catalogue = C.load_catalogue(path_cat)
            labels = D.get_skill_labels(path["skill_id"].tolist())
            chosen = C.select_courses(C.match_courses(catalogue, path, labels), path)
        except Exception as exc:
            st.error(f"Course catalogue could not be used ({type(exc).__name__}: {exc}).")
            return
        if chosen.empty:
            st.info("No course in the catalogue matches these skills.")
        else:
            names = dict(zip(path["skill_id"], path["skill"]))
            covered = set(s for c in chosen["covers"] for s in c)
            st.caption(f"{len(chosen)} courses cover {len(covered)} of "
                       f"{len(path)} skills in your path.")
            view = chosen.assign(skills_covered=chosen["covers"].map(
                lambda ids: ", ".join(names[i] for i in ids)))
            cols = [c for c in ["title", "provider", "level", "duration_hours",
                                "price", "skills_covered", "url"] if c in view.columns]
            st.dataframe(view[cols], hide_index=True, width="stretch",
                         column_config={
                             "title": "Course", "provider": "Provider", "level": "Level",
                             "duration_hours": "Hours", "price": "Price",
                             "skills_covered": "Skills covered",
                             "url": st.column_config.LinkColumn("Link")})
            if "duration_hours" in view.columns and view["duration_hours"].notna().any():
                hours = view["duration_hours"].sum()
                unknown = int(view["duration_hours"].isna().sum())
                weekly = st.slider("Hours per week you can study", 1, 20, 5, key="d2_weekly")
                st.metric("Estimated total", f"{hours:.0f} h ≈ {hours / weekly:.0f} weeks")
                if unknown:
                    st.caption(f"{unknown} course(s) have no duration and are not counted.")
            uncovered = [names[s] for s in path["skill_id"] if s not in covered]
            if uncovered:
                with st.expander(f"Skills without a matching course ({len(uncovered)})"):
                    for skill in uncovered:
                        links = C.search_links(skill)
                        st.markdown(f"**{skill}** — " + " · ".join(
                            f"[{n}]({u})" for n, u in links.items()))
        if path_cat == C.BUNDLED:
            st.caption(C.SOURCE_NOTE)
        return
    st.info("No course catalogue is connected yet, so no specific courses are "
            "recommended. Search links for your top skills:")
    for _, r in path.head(8).iterrows():
        links = C.search_links(r["skill"])
        st.markdown(f"**{r['step']}. {r['skill']}** — " +
                    " · ".join(f"[{name}]({url})" for name, url in links.items()))


def render_progress(path, target_id):
    st.header("4. Learning Progress")
    if path.empty:
        st.info("Nothing to track.")
        return
    key = f"d2_progress::{target_id}"
    progress = st.session_state.setdefault(key, {})

    uploaded = st.file_uploader("Continue a saved plan (CSV downloaded earlier)",
                                type="csv", key=f"d2_upload::{target_id}")
    if uploaded is not None:
        saved = pd.read_csv(uploaded, dtype=str)
        if {"skill_id", "status"} <= set(saved.columns):
            for sid, status in zip(saved["skill_id"], saved["status"]):
                if status in A.PROGRESS_STATES:
                    progress[sid] = status
        else:
            st.warning("This file has no skill_id/status columns.")

    table = path[["step", "skill_id", "skill", "stage"]].copy()
    table["stage"] = table["stage"].map(A.STAGES)
    table["status"] = table["skill_id"].map(progress).fillna("Not started")
    edited = st.data_editor(
        table, hide_index=True, width="stretch", key=f"d2_progress_editor::{target_id}",
        disabled=["step", "skill_id", "skill", "stage"],
        column_config={
            "step": "Step", "skill_id": None, "skill": "Skill", "stage": "Stage",
            "status": st.column_config.SelectboxColumn(
                "Status", options=A.PROGRESS_STATES, required=True),
        })
    st.session_state[key] = dict(zip(edited["skill_id"], edited["status"]))
    share = A.progress_share(edited["status"])
    st.progress(share or 0.0, text=f"{_pct(share)} of your learning path completed")
    st.download_button("Download my plan (CSV)",
                       edited.to_csv(index=False).encode("utf-8"),
                       file_name="taskbridge_learning_plan.csv", mime="text/csv")
    st.caption("Progress is kept while this page is open. Download the plan to "
               "keep it; upload it next time to continue. Saving progress in the "
               "database needs employee login, which is not part of this prototype.")


def render_vacancies(target_title):
    st.header("5. Optional Job Vacancies")
    st.caption(f"Current openings for {target_title}. Nothing is searched until you click.")
    location = st.text_input("Location", "Germany", key="d2_job_location")
    if J.jooble_available():
        if st.button("Search vacancies (Jooble)", key="d2_job_search"):
            try:
                result = J.search_jooble(target_title, location, limit=10)
            except Exception as exc:
                st.error(f"Job search failed ({type(exc).__name__}).")
                return
            st.caption(f"{result['total_count']} results; showing the first "
                       f"{len(result['jobs'])}.")
            if result["jobs"]:
                st.dataframe(pd.DataFrame(result["jobs"]), hide_index=True,
                             width="stretch",
                             column_config={"link": st.column_config.LinkColumn("Link")})
        return
    links = J.search_links(target_title, location)
    cols = st.columns(len(links))
    for col, (name, url) in zip(cols, links.items()):
        col.link_button(f"Search on {name}", url, width="stretch")
    st.caption("Add JOOBLE_API_KEY to .env to show vacancies inside the dashboard.")


# ---------------------------------------------------------------- page
def render_dashboard2(occupation_id=None, target_occupation_id=None, ratings=None):
    st.title("Learning Path")
    st.caption("From your current occupation to a target role: the skills you need, "
               "in which order, and where to learn them.")
    try:
        tables = D.existing_tables()
        source = D.occupation_skill_source(tables)
        occupations = D.get_occupations()
    except Exception as exc:
        st.error(f"Could not load occupational data ({type(exc).__name__}: {exc}). "
                 "Check DATABASE_URL and the branch.")
        return
    if occupations.empty:
        st.info("No occupations available.")
        return

    left, right = st.columns(2)
    with left:
        current_id = occupation_id or _occupation_picker(
            occupations, "Your current occupation", "d2_current")
    with right:
        default_target = target_occupation_id or st.session_state.get(
            "selected_target_occupation_id")
        target_id = target_occupation_id or _occupation_picker(
            occupations, "Target occupation", "d2_target", default_target)
    names = occupations.set_index("occupation_id")["title"].to_dict()
    target_title = names.get(target_id, target_id)
    if current_id == target_id:
        st.warning("Choose a target occupation different from your current one.")
        return

    try:
        target_skills = D.get_occupation_skills(target_id, source)
        current_skills = D.get_occupation_skills(current_id, source)
    except Exception as exc:
        st.error(f"Could not load skills ({type(exc).__name__}: {exc}).")
        return
    if target_skills.empty:
        st.info("No skills are linked to the target occupation.")
        return

    if ratings is None:
        ratings = _ratings_editor(target_skills, current_skills["skill_id"], target_id)
    gap = A.skill_gap(target_skills, ratings)
    needed_ids = A.required_new_skills(gap)["skill_id"].tolist()
    try:
        task_rows = D.get_tasks_for_skills(target_id, needed_ids, tables)
        tasks_by_skill = task_rows.groupby("skill_id")["task_description"] \
                                  .apply(list).to_dict()
    except Exception:
        tasks_by_skill = {}

    # Focus: essential skills always; optional ones only if a task of the role uses them
    hidden = A.hidden_optional(gap, tasks_by_skill.keys(), bool(tasks_by_skill))
    if hidden and st.toggle(f"Include all optional skills (+{len(hidden)} not used in "
                            f"this role's tasks)", value=False, key="d2_all_optional"):
        hidden = set()
    path = A.learning_path(gap, hide=hidden)

    render_required_skills(gap, target_title, hidden)
    st.divider()
    render_learning_path(path, tasks_by_skill, "task_skills" in tables)
    st.divider()
    render_courses(path)
    st.divider()
    render_progress(path, target_id)
    st.divider()
    render_vacancies(target_title)
