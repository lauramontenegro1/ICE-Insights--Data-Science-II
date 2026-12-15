import streamlit as st

st.set_page_config(page_title="Job Matching", layout="wide")

pg = st.navigation(
    [
         st.Page("current_occupation_TEST.py", title="Current Occupation"),
        st.Page("recommended_occ.py", title="Recommended Occupation"),
        st.Page("skills_review.py", title="Review Skills"),
    ]
)
pg.run()