import numpy as np
import pandas as pd
import streamlit as st

import dashboard2_jobmatching as jobmatching


@st.cache_data(ttl=3600, show_spinner="Loading data...")
def load_relations() -> pd.DataFrame:
    conn = st.connection("neon", type="sql")
    df = conn.query(
        """
        SELECT occupation_id, title, skill_id, preferred_label, relation_type
        FROM occupations_skills
        """,
        ttl=3600,
    )
    return jobmatching.map_weights(df)


@st.cache_resource(show_spinner="Building occupation × skill matrix...")
def load_model():
    df = load_relations()
    M, occ_ids, skill_ids = jobmatching.build_matrix(df)
    titles = df.drop_duplicates("occupation_id").set_index("occupation_id")["title"]
    labels = df.drop_duplicates("skill_id").set_index("skill_id")["preferred_label"]
    occ_titles = [titles[o] for o in occ_ids]
    skill_names = [labels[s] for s in skill_ids]
    return M, occ_ids, occ_titles, skill_names


@st.cache_resource(show_spinner=False)
def load_skill_ids():
    df = load_relations()
    return list(df["skill_id"].astype("category").cat.categories)

#for now is using a demo but data comes from first page of user assessment
def get_user_skill_idx(M, cur_idx):
    skill_ids = load_skill_ids()
    user_ids = st.session_state.get("user_skills")
    if user_ids:
        pos = {s: i for i, s in enumerate(skill_ids)}
        return [pos[s] for s in user_ids if s in pos], False
    return jobmatching.skills_of_occupation(M, cur_idx, 1.0), True

#ai_exposure for each occupation that comes from dashboard 1
def get_ai_exposure(occ_ids):
    table = st.session_state.get("ai_exposure")
    if not table:
        return None
    by_str = {str(k): v for k, v in table.items()}
    vals = []
    for o in occ_ids:
        v = table.get(o, by_str.get(str(o)))
        vals.append(np.nan if v is None else float(v))
    arr = np.array(vals, dtype=float)
    return None if np.isnan(arr).all() else arr