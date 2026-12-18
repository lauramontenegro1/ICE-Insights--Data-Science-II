"""Rank occupational profiles independently from employee self-assessments."""
import os
import numpy as np
import pandas as pd
import streamlit as st
from . import matching as M
from . import data as D
from snapshot import relations
from dashboard1.exposure_sources import openai_csv_path, read_openai_scores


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


@st.cache_data(ttl=600, show_spinner=False)
def openai_occupation_scores():
    """OpenAI exposure index per occupation: mean of its tasks' valid scores (0, 0.5 or 1).

    Same scores and same rule as Dashboard 1 (O*NET tasks only, scores from
    cleaning_data/ONET_task_ai_exposure.csv). Occupations without any scored task are absent.
    """
    scores = read_openai_scores(openai_csv_path()).set_index("source_task_id")["openai_exposure_score"]
    links = D.get_occupation_task_sources()
    links["source_task_id"] = links["source_task_id"].astype("string").str.strip()
    links["score"] = links["source_task_id"].map(scores).where(links["source"].eq("O*NET"))
    links["score"] = pd.to_numeric(links["score"], errors="coerce")
    links["score"] = links["score"].where(links["score"].isin([0, 0.5, 1]))
    return links.groupby("occupation_id")["score"].mean().dropna()


def exposure_vector(ids, live=False):
    """AI exposure per occupation, aligned with `ids` (NaN = unknown), or None.

    ROLE_EXPOSURE_CSV (occupation_id, ai_exposure, source) wins if it is set; otherwise, in Neon
    mode, the OpenAI exposure index of Dashboard 1 is computed for every occupation.
    """
    path = os.getenv("ROLE_EXPOSURE_CSV")
    if not path and not live:
        return None
    try:
        if path:
            table = pd.read_csv(path, dtype=str).set_index("occupation_id")
            if table.index.has_duplicates or table.source.nunique() != 1 or table.source.isna().any():
                raise ValueError
            scores = pd.to_numeric(table.ai_exposure, errors="coerce")
            source = table.source.iloc[0]
        else:
            scores = openai_occupation_scores()
            source = "OpenAI exposure index (mean of each occupation's scored tasks, as in AI impact)"
        st.caption("Occupation exposure source · " + source)
        return scores.where(scores.between(0, 1)).reindex(list(map(str, ids))).to_numpy(dtype=float)
    except Exception:
        st.warning("Occupation exposure data unavailable or inconsistent, so the lower-exposure filter cannot be applied.")
        return None


def explain_match(target_title, shared, extra, skills, labels, own=True, n_list=8):
    """Why this role, in plain language: how much is covered, strengths (green) and gaps (orange).

    shared / extra come from M.skill_gap: (skill column, weight) pairs, heaviest first (essential
    before optional). Ratings from the profile (user_all_ratings) order equally weighted strengths.
    """
    ratings = st.session_state.get("user_all_ratings") or {}
    def name(k): return labels[skills[k]].replace("[", "(").replace("]", ")")
    total = len(shared) + len(extra)
    if total == 0:
        return
    strengths = sorted(shared, key=lambda kw: (-kw[1], -ratings.get(skills[kw[0]], -1)))
    st.markdown("#### Why this role?")
    who = "You already have" if own else "Your current occupation already covers"
    st.write(f"{who} **{len(shared)} of the {total}** key skills of **{target_title}**."
             + (" There is no skill gap." if not extra else ""))
    st.progress(len(shared) / total)
    a, b = st.columns(2, gap="medium")
    with a, st.container(border=True):
        st.markdown(f":green[**:material/check_circle: {'What you already bring' if own else 'Skills you share'}**] · {len(shared)}")
        if not strengths:
            st.caption("None of your rated skills is a key requirement of this role." if own
                       else "No key skill is shared with your current occupation.")
        chips = []
        for k, w in strengths[:n_list]:
            r = ratings.get(skills[k])
            chips.append(f":green-badge[{name(k)}" + (f" · {int(r)}/4" if r is not None else "") + "]")
        st.markdown(" ".join(chips))
        if len(strengths) > n_list:
            st.caption(f"+ {len(strengths) - n_list} more")
    with b, st.container(border=True):
        st.markdown(f":orange[**:material/flag: What to learn first**] · {len(extra)}")
        if not extra:
            st.caption("No gap in the key skills.")
        st.markdown(" ".join(f":orange-badge[{name(k)}]" for k, w in extra[:n_list]))
        if len(extra) > n_list:
            st.caption(f"+ {len(extra) - n_list} more")
    st.caption("Essential skills come first in both lists. The number next to a skill is your own rating (0 to 4).")


N_SHOWN = 7   # roles listed beside the best match


def choose_target(df, live):
    names = df.set_index("occupation_id").title.to_dict()
    ids = sorted(names, key=lambda x: names[x].casefold())
    prefix = f"career_{live}"
    default = next((x for x in ids if names[x].lower()=="data analyst"), ids[0])
    confirm = f"confirm_role_{live}"
    previous = st.session_state.get(f"reviewed_{live}")
    pending = st.session_state.get(confirm, False)
    chosen = st.session_state.get(prefix, default)
    # The current occupation comes from the employee profile when there is one.
    profile_occ = st.session_state.get("current_occupation_id")
    profile_ok = profile_occ in names
    if profile_ok:
        pid = st.session_state.get("profile_id")
        if st.session_state.get(prefix + "_profile") != pid:   # new profile: start from its occupation
            st.session_state[prefix] = chosen = profile_occ
            st.session_state[prefix + "_profile"] = pid
            st.session_state[prefix + "_current"] = profile_occ
        pending = False
    if pending and previous:
        goal = st.session_state.get(prefix+"_goal")
        st.info(f"Your goal · {goal}. Choose your current occupation to continue. The two lists may use different job titles.")
        chosen = None
    if profile_occ and not profile_ok:
        st.info("The occupation in your profile has no skill requirements in this data, so choose the closest one below.")
    if profile_ok:
        st.markdown(f"**Current occupation** · {names[profile_occ]}")
        st.caption(f"From your profile {st.session_state.get('profile_id', '')}.")
    if profile_ok and not st.toggle("Use a different current occupation", key=prefix + "_other_occ"):
        current = profile_occ
        st.session_state[prefix + "_current"] = profile_occ
    else:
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
    if current not in roles:
        st.warning("Your current occupation has no skill requirements in the data, so other roles cannot be compared with it.")
        return current
    cur = roles.index(current)
    exposure = exposure_vector(roles, live)
    # Only occupations with LOWER AI exposure than the current one are suggested: equal, higher and
    # unknown scores are blocked.
    filtered = exposure is not None and np.isfinite(exposure[cur])
    if not filtered:
        exposure = None
        st.warning("AI exposure data for your current occupation is unavailable, so the lower-exposure filter cannot be applied. "
                   "These suggestions compare skills only.")
    top, scores = M.recommend(matrix, cur, len(roles), exposure, True)
    ranked = [dict(id=roles[i], match_score=float(s),
                   ai_exposure=float(exposure[i]) if exposure is not None else None)
              for i,s in zip(top,scores) if s > 0]
    if not ranked:
        st.info("No occupation with lower AI exposure than your current one shares skills with it." if filtered
                else "No other occupation shares skills with your current one.")
        return current
    by_id = {x["id"]: x for x in ranked}
    shown = ranked[:N_SHOWN]
    pick_key = f"{prefix}_{current}_sim"
    if st.session_state.get(pick_key) not in by_id:
        st.session_state[pick_key] = shown[0]["id"]
    target = st.session_state[pick_key]
    cur_exp = float(exposure[cur]) if filtered else None

    def select(i):
        st.session_state[pick_key] = i

    def select_other():
        st.session_state[pick_key] = st.session_state[pick_key + "_browse"]

    main, side = st.columns([2, 1], gap="large")
    row = by_id[target]
    with side:
        st.subheader("Matching occupations")
        st.caption("Ordered by skill similarity" + (f" · AI exposure of your current role: {cur_exp:.2f}" if filtered else ""))
        for rank, x in enumerate(shown, 1):
            tail = f" · AI {x['ai_exposure']:.2f}" if filtered else ""
            st.button(f"{rank}. {names[x['id']]} — {x['match_score']:.0%}{tail}", key=f"{pick_key}_btn_{x['id']}",
                      on_click=select, args=(x["id"],), width="stretch",
                      type="primary" if x["id"] == target else "secondary")
        rest = [x["id"] for x in ranked[N_SHOWN:]]
        if rest:
            st.selectbox("More matching occupations", rest, index=None, placeholder="Search more roles",
                         format_func=lambda i: f"{names[i]} — {by_id[i]['match_score']:.0%}",
                         key=pick_key + "_browse", on_change=select_other)
    # The employee's own skills (rating 1-4 in the profile); without a profile, the skills of the
    # current occupation stand in for them, as before.
    skill_pos = {s: i for i, s in enumerate(skills)}
    mine = [skill_pos[s] for s in st.session_state.get("user_skills", []) if s in skill_pos]
    have = mine or M.skills_of_occupation(matrix, cur)
    shared, extra = M.skill_gap(matrix, roles.index(target), have, 0.5)
    labels = df.set_index("skill_id").skill.to_dict()
    with main:
        st.header(names[target])
        st.caption("Best match" if target == shown[0]["id"] else f"Option {ranked.index(row) + 1} of {len(ranked)}")
        c1, c2 = st.columns(2, gap="medium")
        with c1, st.container(border=True):
            st.caption("Matching score")
            st.markdown(f"<div style='font-size:2.8rem;font-weight:700;line-height:1.1'>{row['match_score']:.0%}</div>",
                        unsafe_allow_html=True)
            st.progress(min(1.0, row["match_score"]))
        if filtered:
            diff = row["ai_exposure"] - cur_exp
            with c2, st.container(border=True):
                st.caption("AI exposure")
                st.markdown(f"<div style='font-size:2.8rem;font-weight:700;line-height:1.1'>{row['ai_exposure']:.2f}</div>",
                            unsafe_allow_html=True)
                st.caption(f"{abs(diff):.2f} lower than your current role ({cur_exp:.2f})")
        st.caption(f"Compared with your {len(mine)} rated skills from your profile." if mine
                   else f"Compared with the essential skills of {names[current]}.")
        explain_match(names[target], shared, extra, skills, labels, own=bool(mine))
        with st.expander("Compare role requirements"):
            basis = "your rated skills" if mine else f"the essential skills of {names[current]}"
            st.write(f"Weighted overlap · {M.role_match(matrix, roles.index(target), have):.0%} of {names[target]} is covered by {basis}.")
            st.caption("The ranking compares whole roles. Neither score measures your ability.")
            if st.checkbox("Show all requirements by category", key="details_"+pick_key):
                st.dataframe(pd.DataFrame([
                    {"Requirement": "Essential" if w >= 1 else "Optional",
                     "Skill": labels[skills[i]], "Comparison": status}
                    for status, items in [("Shared", shared), ("Additional", extra)] for i,w in items
                ]), hide_index=True, width="stretch")
        with st.expander("How roles are ranked"):
            st.write("Roles are ordered by skill similarity: cosine similarity between occupation requirements. Essential skills weigh 1 and optional skills 0.5. Only roles that share skills are suggested. Your ratings affect learning, not this ranking.")
            st.write("AI exposure is shown beside each role and is not part of the ranking. Roles whose AI exposure is equal to, higher than or unknown compared with your current occupation are left out. Neither score estimates hiring chances.")
    st.divider()
    st.write(f"Selected: **{names[target]}** ({row['match_score']:.0%} match). Review its skills below.")
    return target