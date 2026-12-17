"""Rank occupational profiles independently from employee self-assessments."""
import os
import numpy as np
import pandas as pd
import streamlit as st
from . import matching as M
from .career_ranking import rank_careers
from . import data as D
from snapshot import relations


@st.cache_data(ttl=600, show_spinner=False)
def load_roles(live):
    if not live:
        return relations()
    src = D.occupation_skill_source()
    return D.query(f"""SELECT os.occupation_id, o.title, k.id AS skill_id,
        k.preferred_label AS skill, k.description, k.skill_type,
        os.{src['relation']} AS relation_type
        FROM public.{src['table']} os
        JOIN public.occupations o ON o.id=os.occupation_id
        JOIN public.skills k ON k.id=os.skill_id""")


def exposure_vector(ids):
    path = os.getenv("ROLE_EXPOSURE_CSV")
    if not path:
        return None
    try:
        table = pd.read_csv(path, dtype=str).set_index("occupation_id")
        if table.index.has_duplicates or table.source.nunique() != 1 or table.source.isna().any():
            raise ValueError
        scores = pd.to_numeric(table.ai_exposure, errors="coerce")
        st.caption("Occupation exposure source · " + table.source.iloc[0])
        return scores.where(scores.between(0, 1)).reindex(list(map(str, ids))).to_numpy()
    except Exception:
        st.warning("Occupation exposure file unavailable or inconsistent. Using skill similarity only.")
        return None


def choose_target(df, live):
    names = df.set_index("occupation_id").title.to_dict()
    ids = sorted(names, key=lambda x: names[x].casefold())
    prefix = f"career_{live}"
    default = next((x for x in ids if names[x].lower()=="data analyst"), ids[0])
    confirm = f"confirm_role_{live}"
    previous = st.session_state.get(f"reviewed_{live}")
    pending = st.session_state.get(confirm, False)
    chosen = st.session_state.get(prefix, default)
    if pending and previous:
        goal = st.session_state.get(prefix+"_goal")
        st.info(f"Your goal · {goal}. Choose your current occupation to continue. The two lists may use different job titles.")
        chosen = None
    current = st.selectbox("Current occupation", ids, format_func=names.get,
        index=ids.index(chosen) if chosen in ids else None,
        placeholder="Search for your occupation", key=prefix+"_current")
    if current is None:
        return None
    st.session_state[confirm] = False
    st.session_state[prefix] = current
    direction = st.segmented_control("Development goal", ["Grow in my role", "Explore other roles"],
        default=st.session_state.get(prefix+"_goal", "Grow in my role"), key=prefix+"_direction")
    if direction:
        st.session_state[prefix+"_goal"] = direction
    if direction != "Explore other roles":
        return current
    matrix, roles, skills = M.build_matrix(M.map_weights(df))
    cur = roles.index(current)
    exposure = exposure_vector(roles)
    mode = "Skill similarity"
    if exposure is not None and np.isfinite(exposure[cur]):
        mode = st.radio("Ranking", [mode, "Lower exposure only", "Experimental 60/40"], horizontal=True)
    else:
        st.caption("These suggestions compare skills only. Comparable AI scores are unavailable.")
    lower = mode == "Lower exposure only"
    top, scores = M.recommend(matrix, cur, len(roles), exposure if lower else None, True)
    ranked = [dict(id=roles[i], match_score=float(s),
                   ai_exposure=exposure[i] if exposure is not None else None)
              for i,s in zip(top,scores) if s > 0]
    if mode.startswith("Experimental"):
        ranked = rank_careers([x for x in ranked if np.isfinite(x["ai_exposure"])])
    with st.expander("How roles are ranked"):
        st.write("Cosine similarity compares occupation requirements. Essential skills weigh 1 and optional skills 0.5. Only positive overlaps are suggested. Your ratings affect learning, not this ranking.")
        st.write("With comparable scores, the lower-exposure filter excludes equal, higher and unknown values. Experimental ranking uses 60% similarity + 40% inverse exposure for known scores. Neither estimates hiring chances.")
    picks = {x["id"]: x for x in ranked[:7]}
    def label(i):
        if i not in picks:
            return names[i]
        row = picks[i]
        return f"{names[i]} · {row.get('final_score', row['match_score']):.1%}"
    opts = list(picks) + [i for i in ids if i not in picks and i != current]
    if not opts:
        return current
    st.caption(f"The first {len(picks)} options show how similar the roles’ skill requirements are. You can also choose any other role below.")
    pick_key = f"{prefix}_{current}_{mode}"
    saved = st.session_state.get(pick_key)
    target = st.selectbox("Target occupation", opts, format_func=label,
                          index=opts.index(saved) if saved in opts else 0, key="select_"+pick_key)
    st.session_state[pick_key] = target
    have = M.skills_of_occupation(matrix, cur)
    shared, extra = M.skill_gap(matrix, roles.index(target), have, 0.5)
    labels = df.set_index("skill_id").skill.to_dict()
    with st.expander("Compare role requirements", expanded=True):
        st.write(f"The two roles share {len(shared)} requirements when we compare the essential skills of {names[current]} with all requirements of {names[target]}. Review the additional skills below to see which ones you already know.")
        st.caption("The ranking compares whole roles. Weighted overlap measures how much of the target role is covered by the current role’s essential skills. Neither score measures your ability.")
        st.write(f"Weighted overlap · {M.role_match(matrix, roles.index(target), have):.0%}")
        for title, items in [("Shared requirements", shared), ("Additional requirements", extra)]:
            st.write(f"**{title} ({len(items)})** · " + (", ".join(labels[skills[i]] for i,_ in items[:4]) or "None"))
        if st.checkbox("Show all requirements by category", key="details_"+pick_key):
            st.dataframe(pd.DataFrame([
                {"Requirement": "Essential" if w >= 1 else "Optional",
                 "Skill": labels[skills[i]], "Comparison": status}
                for status, items in [("Shared", shared), ("Additional", extra)] for i,w in items
            ]), hide_index=True, width="stretch")
        if target in picks and exposure is not None:
            st.caption("Skill similarity · {:.1%} | Exposure · {}".format(picks[target]["match_score"],picks[target]["ai_exposure"] if np.isfinite(picks[target]["ai_exposure"]) else "N/A"))
    return target

