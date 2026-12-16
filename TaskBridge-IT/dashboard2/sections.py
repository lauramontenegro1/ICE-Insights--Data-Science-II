from io import BytesIO
import pandas as pd
import plotly.express as px
import streamlit as st

from . import analytics as A
from . import courses as C
from . import data as D
from . import jobs as J
from .styles import PRIMARY, STATUS_COLORS, STAGE_COLORS


# ---------------------------------------------------------------- helpers
def plural(n, name):
    return name if n == 1 else name + "s"


def study_time(hours, weekly):
    if hours <= 0:
        return "Unavailable"
    weeks = hours / weekly
    duration = "under 1 week" if weeks < 1 else f"{weeks:.1f} {plural(round(weeks, 1), 'week')}"
    return f"{hours:g} h · {duration}"


def _pct(value):
    return "N/A" if value is None else f"{value:.0%}"


# ---------------------------------------------------------------- sections
def render_required_skills(gap, target_title):
    st.header("Skills to develop")
    st.caption(f"Development priorities for {target_title} "
               "(rating 0–2), ordered by priority.")
    ready = A.readiness(gap)
    needed = A.required_new_skills(gap)
    a, b, c, d = st.columns(4)
    a.metric("Rated essentials covered", _pct(ready["essential"]))
    b.metric("New skills", int((gap["status"] == "New skill").sum()))
    c.metric("Develop further", int((gap["status"] == "Develop further").sum()))
    d.metric("Already covered", int((gap["rating"] >= 3).sum()))

    # Overview: essential and optional skills, split by how much training they need
    overview = (gap.assign(kind=gap["relation_type"].str.capitalize())
                   .groupby(["kind", "status"]).size().reset_index(name="skills"))
    fig = px.bar(overview, x="skills", y="kind", color="status", orientation="h",
                 color_discrete_map=STATUS_COLORS, height=240, text="skills",
                 category_orders={"status": list(STATUS_COLORS),
                                  "kind": ["Essential", "Optional"]},
                 labels={"skills": "Number of skills", "kind": "", "status": ""})
    fig.update_layout(margin=dict(l=0, r=10, t=10, b=0), legend_orientation="h",
                      legend_y=-0.35)
    st.plotly_chart(fig, width="stretch", config={"displayModeBar": False},
                    key="d2_gap_overview")

    if needed.empty:
        st.success("All rated skills are at level 3 or above.")
        st.dataframe(gap[["skill","relation_type","rating","status"]], hide_index=True)
        return
    st.dataframe(
        needed[["skill", "relation_type", "skill_type", "rating", "status", "priority"]],
        hide_index=True, width="stretch",
        column_config={"skill": "Skill", "relation_type": "Essential / optional",
                       "skill_type": "Type", "rating": "Your rating",
                       "status": "Status", "priority": "Priority"})
    with st.expander("How is priority calculated?"):
        st.markdown(
            "**priority = (3 × essential + 1 × optional + 2 × demand) × (4 − rating) / 4**\n\n"
            "- *essential / optional*: from ESCO (1 or 0)\n"
            "- *demand*: share of job ads mentioning the skill; unavailable here, so the demand term is omitted\n"
            "- *(4 − rating) / 4*: size of your gap (1 = no knowledge, 0 = already strong)\n\n"
            "So an essential skill you don't know scores 3.0; an optional skill "
            "you know at level 2 scores 0.5.")
    covered = gap[gap["rating"] >= 3]
    if not covered.empty:
        with st.expander(f"Skills you can transfer ({len(covered)})"):
            st.dataframe(covered[["skill", "relation_type", "rating", "status"]],
                         hide_index=True, width="stretch")


def render_learning_path(path, tasks_by_skill):
    st.header("Personalised learning path")
    st.caption("Learn essential concepts first, then apply them, then add optional skills.")
    if path.empty:
        st.info("No training steps for the rated skills.")
        return
    for stage_no, stage_name in A.STAGES.items():
        rows = path[path["stage"] == stage_no]
        if rows.empty:
            continue
        first = stage_no == path["stage"].min()
        with st.expander(f"{stage_name} · {len(rows)} {plural(len(rows), 'skill')}", expanded=first):
            for _, r in rows.iterrows():
                st.markdown(f"**{r['step']}. {r['skill']}** — {r['status'].lower()}, "
                            f"priority {r['priority']}")
                details = []
                if isinstance(r["description"], str) and r["description"]:
                    details.append(r["description"][:220] +
                                   ("…" if len(r["description"]) > 220 else ""))
                tasks = tasks_by_skill.get(r["skill_id"], [])
                if tasks:
                    details.append("Possible task links (model suggestions) · " + "; ".join(tasks[:2]))
                if details:
                    st.caption("  \n".join(details))
    if not tasks_by_skill:
        st.caption("No linked task examples are available for this role.")


def render_courses(path, live):
    st.header("Course matches")
    if path.empty:
        st.info("No rated skills require courses.")
        return
    st.caption("Suggestions use skill labels in course titles or tags, plus mapped skill IDs when available. Check the syllabus before enrolling.")
    path_cat = C.catalogue_path()
    if path_cat and path_cat.exists():
        try:
            catalogue = C.load_catalogue(path_cat)
            labels = pd.DataFrame(columns=["skill_id","label"])
            if live:
                try:
                    labels = D.get_skill_labels(path["skill_id"].tolist())
                except Exception:
                    st.caption("Alternative skill labels unavailable.")
            else:
                catalogue = catalogue.drop(columns="esco_skill_ids", errors="ignore")
            chosen = C.select_courses(C.match_courses(catalogue, path, labels), path)
        except Exception as exc:
            st.error(f"Course catalogue could not be used ({type(exc).__name__}).")
            return
        if chosen.empty:
            st.info("No course in the catalogue matches these skills.")
            for skill in path.skill.head(5):
                st.markdown(f"Search for **{skill}** · " + " · ".join(
                    f"[{name}]({url})" for name,url in C.search_links(skill).items()))
        else:
            names = dict(zip(path["skill_id"], path["skill"]))
            covered = set(s for c in chosen["covers"] for s in c)
            st.caption(f"Course matches: {len(chosen)} · Skills covered: {len(covered)} of {len(path)}")
            view = chosen.assign(skills_covered=chosen["covers"].map(
                lambda ids: ", ".join(names[i] for i in ids)))
            cols = [c for c in ["title", "url", "provider", "level", "duration_hours",
                                "price", "skills_covered"] if c in view.columns]
            st.dataframe(view[cols], hide_index=True, width="stretch",
                         column_config={
                             "title": "Course", "provider": "Provider", "level": "Level",
                             "duration_hours": "Hours", "price": "Price",
                             "skills_covered": "Skills covered",
                             "url": st.column_config.LinkColumn("Course link", display_text="Open", width="small")})
            if "duration_hours" in view.columns and view["duration_hours"].notna().any():
                hours = view["duration_hours"].sum()
                unknown = int(view["duration_hours"].isna().sum())
                weekly = st.slider("Hours per week you can study", 1, 20, 5, key="d2_weekly")
                st.metric("Estimated total", study_time(hours, weekly))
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
    st.header("Learning progress")
    if path.empty:
        st.info("Nothing to track.")
        return
    key = f"d2_progress::{target_id}"
    progress = st.session_state.setdefault(key, {})

    uploaded = st.file_uploader("Continue a saved plan (CSV downloaded earlier)",
                                type="csv", key=f"d2_upload::{target_id}")
    if uploaded is not None and st.button("Restore progress"):
        try:
            saved = pd.read_csv(BytesIO(uploaded.getvalue()), dtype=str)
        except Exception:
            st.warning("Could not read the plan. Use a downloaded CSV.")
            saved = pd.DataFrame()
        if {"skill_id", "status"} <= set(saved.columns):
            for sid, status in zip(saved["skill_id"], saved["status"]):
                if status in A.PROGRESS_STATES:
                    progress[sid] = status
        else:
            st.warning("This file has no skill_id/status columns.")

    table = path[["step", "skill_id", "skill", "stage"]].copy()
    table["stage"] = table["stage"].map(A.STAGES)
    table["status"] = table["skill_id"].astype(str).map(progress).fillna("Not started")
    edited = st.data_editor(
        table, hide_index=True, width="stretch", key=f"d2_progress_editor::{target_id}::{tuple(table.skill_id)}",
        disabled=["step", "skill_id", "skill", "stage"],
        column_config={
            "step": "Step", "skill_id": None, "skill": "Skill", "stage": "Stage",
            "status": st.column_config.SelectboxColumn(
                "Status", options=A.PROGRESS_STATES, required=True),
        })
    progress.update(zip(edited["skill_id"].astype(str), edited["status"]))
    share = A.progress_share(edited["status"])
    st.progress(share or 0.0, text=f"{_pct(share)} of your learning path completed")
    st.download_button("Download my plan (CSV)",
                       edited.to_csv(index=False).encode("utf-8"),
                       file_name="taskbridge_learning_plan.csv", mime="text/csv")
    st.caption("Progress is kept while this page is open. Download the plan to "
               "keep it; upload it next time to continue. Saving progress in the "
               "database needs employee login, which is not part of this prototype.")



