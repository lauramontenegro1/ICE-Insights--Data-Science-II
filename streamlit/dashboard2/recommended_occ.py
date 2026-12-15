import numpy as np
import streamlit as st

import dashboard2_jobmatching as jobmatch
from common_data import get_ai_exposure, get_user_skill_idx, load_model

MIN_IMPORTANCE = 1.0   # only essential skills
N_OTHERS = 6           # other options
EXCLUDE_UNKNOWN = True  # True: does not recommed occupations without ai exposure

M, occ_ids, occ_titles, skill_names = load_model()

st.title("Recommended Occupation")

# current occupation / for now using test page to get info but change to cv reading page
cur_id = st.session_state.get("current_occupation_id")
if cur_id not in occ_ids:
    st.info("We don't know your current occupation yet. Please select it first.")
    st.page_link("current_occupation_TEST.py", label="Select my current occupation")
    st.stop()
cur_idx = occ_ids.index(cur_id)
st.caption(f"Based on your current occupation: **{occ_titles[cur_idx]}**")
have_idx, is_demo = get_user_skill_idx(M, cur_idx)


# AI exposure: never recommend an occupation more exposed to AI than the current one
exposure = get_ai_exposure(occ_ids)
if exposure is None:
    st.warning("AI exposure scores were not provided yet, so the AI exposure filter is OFF.")
elif jobmatch.too_exposed_mask(exposure, cur_idx) is None:
    st.warning(f"No AI exposure score for {occ_titles[cur_idx]}, so the AI exposure filter is OFF.")
else:
    st.caption(f"AI exposure filter ON: only occupations with AI exposure ≤ {exposure[cur_idx]:.2f} "
               f"(your current occupation).")

# recommendations
top_idx, top_scores = jobmatch.recommend(M, cur_idx, N_OTHERS + 1, exposure, EXCLUDE_UNKNOWN)
if len(top_idx) == 0:
    st.info("No occupation matches your skills with an AI exposure lower than or equal to your current one.")
    st.stop()
scores = {int(j): float(s) for j, s in zip(top_idx, top_scores)}
best = int(top_idx[0])
others = [int(j) for j in top_idx[1:]]

# redo best match if current occupation changes (or the previous selection is no longer a valid recommendation)
if st.session_state.get("_rec_for") != cur_idx or st.session_state.get("selected_idx") not in scores:
    st.session_state["_rec_for"] = cur_idx
    st.session_state["selected_idx"] = best
selected = st.session_state["selected_idx"]


def select(j: int):
    st.session_state["selected_idx"] = j


main, side = st.columns([2, 1], gap="large")

# best recommendatio + other options
with main:
    name_col, score_col = st.columns([3, 1])
    name_col.header(occ_titles[best])
    score_col.metric("Matching score", f"{scores[best]:.0%}")
    if exposure is not None and not np.isnan(exposure[best]):
        st.caption(f"AI exposure: {exposure[best]:.2f}")

    has, missing = jobmatch.skill_gap(M, best, have_idx, MIN_IMPORTANCE)
    st.markdown("**Reason**")
    st.write(jobmatch.reason(occ_titles[best], has, missing, skill_names))

    st.button(
        "Select this occupation",
        key="sel_best",
        on_click=select,
        args=(best,),
        type="primary" if selected == best else "secondary",
    )

with side:
    st.subheader("Other matching occupations")
    for j in others:
        st.button(
            f"{occ_titles[j]} — {scores[j]:.0%}",
            key=f"sel_{j}",
            on_click=select,
            args=(j,),
            width="stretch",
            type="primary" if selected == j else "secondary",
        )

# choose new occupation and follow to skills review
st.divider()
st.write(f"Selected: **{occ_titles[selected]}** ({scores[selected]:.0%} match)")

if st.button("Choose occupation and review skills", type="primary"):
    st.session_state["target_occupation_id"] = occ_ids[selected]
    st.switch_page("skills_review.py")