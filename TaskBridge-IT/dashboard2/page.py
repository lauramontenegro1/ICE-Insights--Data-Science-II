from datetime import datetime, timezone
import pandas as pd
import streamlit as st
from . import analytics as A, data as D, jobs as J, sections as S
from .explore import choose_target, load_roles
from .focus import choose_scope, examples_for


def vacancies(title):
    st.subheader("Job opportunities")
    location = st.text_input("Location", "Germany", key="jobs_location").strip()
    if not location:
        st.info("Enter a location to search.")
        return
    if J.jooble_available():
        if st.button("Search Jooble", type="primary"):
            try:
                result = J.search_jooble(title, location)
                st.caption(f"Jooble · {datetime.now(timezone.utc):%Y-%m-%d UTC} · Total reported: {result['total_count'] if result['total_count'] is not None else 'unknown'}")
                if result["jobs"]:
                    st.dataframe(pd.DataFrame(result["jobs"]), hide_index=True,
                                 column_config={"link": st.column_config.LinkColumn("Listing")})
                else:
                    st.info("No listings returned for this search.")
            except Exception:
                st.warning("Jooble is unavailable. Try a direct search below.")
    else:
        st.caption("Live listings are not connected. Open a search directly with a provider.")
    for col, (name,url) in zip(st.columns(2), J.search_links(title, location).items()):
        col.link_button("Search "+name, url, width="stretch")
    st.caption("Job listings do not affect your skill priorities or occupation ranking.")



def render_dashboard2(live):
    from ui import intro, navigate
    intro("02  /  Career pathways & personalised learning", "Which skills should I build next?",
          "Stay in your role or compare alternatives. Rate the skills you want to improve to get a learning plan and course suggestions. You can browse jobs without rating any skills.")
    reviewed = st.session_state.get(f"reviewed_{live}")
    if reviewed:
        st.caption(f"Last viewed in AI impact · {reviewed[1]}. Check your occupation below. Task exposure does not determine your skills.")
    st.button("Review AI impact", icon=":material/arrow_back:", key="back_impact",
              on_click=navigate, args=("AI impact", live))
    try:
        df = load_roles(live)
        if df.empty or df[["occupation_id","skill_id","skill","title"]].isna().any().any():
            raise ValueError
        df = df[df.relation_type.isin(["essential","optional"])].drop_duplicates()
        if df.empty or df.duplicated(["occupation_id","skill_id"]).any():
            raise ValueError
    except Exception:
        st.error("Occupation and skill links are unavailable. Check the source or switch to repository data.")
        return
    target = choose_target(df, live)
    if target is None:
        return
    rows = df[df.occupation_id==target].sort_values(["relation_type","skill"]).copy()
    title = rows.title.iloc[0]
    key = f"{live}_{target}"
    st.subheader(title[:1].upper()+title[1:])
    count = rows.relation_type.eq("essential").sum()
    st.caption(f"{count} essential · {len(rows)-count} optional skills")
    try:
        examples = examples_for(target, tuple(rows.skill_id), live)
    except Exception:
        examples = {}
        st.warning("Task links could not be loaded. You can still review all skills.")
    visible = choose_scope(rows, examples, key)
    skills, learn, jobs = st.tabs(["Skill review", "Learning plan", "Job opportunities"])
    ratings = st.session_state.setdefault("ratings_"+key, {})
    # Start from the ratings given in the employee profile (0-4, by skill id), once per profile.
    profile_ratings = st.session_state.get("user_all_ratings") or {}
    seed_key = "ratings_seeded_" + key
    if profile_ratings and st.session_state.get(seed_key) != st.session_state.get("profile_id"):
        for sid in rows.skill_id:
            if sid in profile_ratings and sid not in ratings:
                ratings[sid] = int(profile_ratings[sid])
        st.session_state[seed_key] = st.session_state.get("profile_id")
    with skills:
        st.write("Double-click a cell under Your rating. Select Update learning plan before changing filters to keep your ratings. Then open Learning plan.")
        if profile_ratings:
            st.caption("Ratings you gave in your profile are filled in. Change any of them here.")
        with st.expander("Rating guide · 0 to 4"):
            for value in A.RATING_LABELS.values():
                st.write(value)
        # Skills of this role that nobody has rated yet are not part of the gap or the learning path.
        unrated = rows[~rows.skill_id.isin(ratings)]
        only_unrated = False
        if unrated.empty:
            st.success(f"All {len(rows)} skills of this role are rated.")
        else:
            with st.container(border=True):
                st.markdown(f"**{len(unrated)} of {len(rows)} skills of this role are not rated yet.**")
                st.caption("Only rated skills appear in Skills to develop and in the learning path. "
                           "Rate the missing ones for a complete plan.")
                only_unrated = st.toggle("Show only the skills I haven't rated", key="only_unrated_"+key)
        table = visible[["skill","relation_type","skill_type","skill_id"]].reset_index(drop=True)
        if only_unrated:
            table = table[table.skill_id.isin(unrated.skill_id)].reset_index(drop=True)
            if table.empty:
                st.info("The unrated skills are hidden by your current filter. Include all optional skills to see them.")
        table.insert(0,"rating",table.skill_id.map(ratings).astype("Int64"))
        with st.form("review_"+key):
            edited = st.data_editor(table, height=315, width="stretch", hide_index=True,
                disabled=["skill","relation_type","skill_type","skill_id"],
                column_config={"skill_id":None, "skill":"Skill", "relation_type":"Requirement",
                    "skill_type":"Type","rating":st.column_config.SelectboxColumn("Your rating",options=list(range(5)))})
            if st.form_submit_button("Update learning plan", type="primary"):
                for sid in table.skill_id:   # only the rows on screen are replaced
                    ratings.pop(sid, None)
                ratings.update({r.skill_id:int(r.rating) for r in edited.dropna(subset=["rating"]).itertuples()})
        rated = rows[rows.skill_id.isin(ratings)]
        included = rated[rated.skill_id.isin(visible.skill_id)]
        st.caption(f"{len(included)} of {len(visible)} visible skills rated · Metrics use these ratings only.")
        if len(included) < len(rated):
            st.caption(f"Saved ratings outside the current view: {len(rated)-len(included)}.")
        if not included.empty:
            gap = A.skill_gap(rated, ratings)
            gap["demand"] = pd.NA
            hidden = A.hidden_optional(gap, examples.keys(), len(visible) < len(rows))
            path = A.learning_path(gap, hide=hidden)
            S.render_required_skills(gap[gap.skill_id.isin(visible.skill_id)], title)
    with learn:
        if included.empty:
            st.info("Rate a visible skill in Skill review and select Update learning plan, or include all optional skills to view saved ratings.")
        else:
            if path.skill_type.isna().any():
                st.caption("Untyped essential skills appear in practice. Review these manually.")
            S.render_learning_path(path, examples)
            S.render_courses(path, live)
            S.render_progress(path, key)
    with jobs:
        vacancies(title)