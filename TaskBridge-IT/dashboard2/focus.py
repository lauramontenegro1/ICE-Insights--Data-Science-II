"""Task evidence for the selected occupation. Keep unknown coverage explicit."""
from pathlib import Path
import pandas as pd
import streamlit as st
from . import data as D

DATA = Path(__file__).resolve().parents[1] / "data"


@st.cache_data(show_spinner=False)
def snapshot_links():
    links = pd.read_csv(DATA / "task_links.csv", dtype=str)
    tasks = pd.read_csv(DATA / "linked_tasks.csv", dtype=str)
    return links.merge(tasks, on="task_id", validate="m:1")


@st.cache_data(ttl=600, show_spinner=False)
def examples_for(target, skill_ids, live):
    if live:
        rows = D.get_tasks_for_skills(target, list(skill_ids))
    else:
        links = snapshot_links()
        rows = links.loc[(links.occupation_id == target) & links.skill_id.isin(skill_ids)
                         & links.validation.notna() & links.validation.ne("rejected")].copy()
    if rows.empty:
        return {}
    rows["similarity"] = pd.to_numeric(rows.similarity, errors="coerce")
    return (rows.dropna(subset=["task_description"]).sort_values("similarity", ascending=False)
            .drop_duplicates(["skill_id", "task_description"])
            .groupby("skill_id").task_description.apply(list).to_dict())


def choose_scope(rows, examples, key):
    # Filter requirements separately from gap analysis. Never assign a rating here.
    extra = rows.relation_type.eq("optional") & ~rows.skill_id.isin(examples)
    if not examples:
        st.caption("No task links available for this role. All optional skills remain visible.")
        return rows
    n = int(extra.sum())
    all_skills = False
    if n:
        all_skills = st.toggle(f"Include all optional skills (+{n})", key="all_"+key)
    visible = rows if all_skills else rows.loc[~extra]
    st.caption(f"Showing {len(visible)} of {len(rows)} skills. All essential skills are included. "
               "The focused list also includes optional skills linked to this role’s tasks.")
    with st.expander("How task links are estimated"):
        st.write("The team matched task and skill descriptions using text similarity. "
                 "These links can be unverified candidates. A missing link does not mean a skill is irrelevant. "
                 "The filter changes your learning plan, course suggestions and progress list, not the career ranking.")
    if n and not all_skills:
        with st.expander(f"Other optional skills without a task link ({n})"):
            st.caption("Turn on Include all optional skills to rate these. Saved ratings are retained when you switch back.")
            for skill in rows.loc[extra, "skill"]:
                st.write("• " + skill)
    return visible
