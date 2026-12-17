"""Local copies of the repository's cleaned source tables."""
from pathlib import Path
import pandas as pd
import streamlit as st

ROOT = Path(__file__).resolve().parent / "cleaning_data"


@st.cache_data(show_spinner=False)
def onet():
    df = pd.read_csv(ROOT / "ONET_task_ai_exposure.csv", dtype=str).rename(columns={
        "occupation_id_onet": "occupation_id", "canonical_title_onet": "title",
        "antropic_task_exposure_score": "time_share"})
    df["source"] = "O*NET"
    df["source_task_id"] = df.task_id
    df["exposure_score"] = float("nan")  # No independent ILO crosswalk here.
    return df


@st.cache_data(show_spinner=False)
def relations():
    links = pd.read_csv(ROOT / "occupation_skills.csv", dtype=str)
    skills = pd.read_csv(ROOT / "skills.csv", dtype=str)
    return links.merge(skills.drop(columns="skill_label"), how="left",
                       on="skill_label_key", validate="many_to_one").rename(columns={
        "canonical_title": "title", "skill_label_key": "skill_id",
        "skill_label": "skill", "definition": "description",
        "occupation_skill_relation_type": "relation_type"})

