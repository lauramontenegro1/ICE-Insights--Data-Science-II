"""Shared navigation, orientation and explicit transfers between workspaces."""
import os
import streamlit as st


def navigate(destination, live, goal=None):
    st.session_state.workspace = destination
    if goal:
        st.session_state[f"career_{live}_goal"] = goal
        st.session_state[f"confirm_role_{live}"] = True


def scroll_top_on_page_change(page):
    """Streamlit keeps the scroll position when the page changes: go back to the top once."""
    if st.session_state.get("_last_page") == page:
        return
    first_run = "_last_page" not in st.session_state
    st.session_state["_last_page"] = page
    if first_run:
        return
    import uuid
    import streamlit.components.v1 as components
    components.html(
        f"""<script>/* {uuid.uuid4().hex} */
        const go = () => {{
          const doc = window.parent.document;
          for (const s of ['[data-testid="stMain"]', '[data-testid="stAppViewContainer"]', 'section.main']) {{
            const e = doc.querySelector(s);
            if (e) e.scrollTo({{ top: 0 }});
          }}
          window.parent.scrollTo({{ top: 0 }});
        }};
        go(); setTimeout(go, 150); setTimeout(go, 500);
        </script>""", height=0)


def intro(section, question, description):
    st.markdown(f'<div class="tb-label">{section}</div>', unsafe_allow_html=True)
    st.title(question)
    st.write(description)


def next_steps(live):
    with st.container(border=True):
        st.subheader("What would you like to do next?")
        st.write("Build skills for the work you do now, or see which other roles use similar skills.")
        a, b = st.columns(2)
        for col, goal, icon in [(a, "Grow in my role", "school"), (b, "Explore other roles", "explore")]:
            col.button(goal, icon=f":material/{icon}:", type="primary" if col is a else "secondary",
                       width="stretch", key="go_"+icon, on_click=navigate,
                       args=("Career pathways", live, goal))
        st.caption("You’ll confirm your occupation in Career pathways. Your task selection stays here.")


def shell():
    st.set_page_config(page_title="TaskBridge IT", layout="wide", page_icon=":material/hub:")
    st.markdown("""<style>
    .block-container {max-width:1180px;padding-top:3.7rem;padding-bottom:4rem}
    h1 {font-size:clamp(1.65rem,2.4vw,2.15rem)!important;letter-spacing:-.035em;padding:.35rem 0!important}
    h2 {font-size:1.32rem!important;letter-spacing:-.02em}
    h3 {font-size:1.13rem!important}
    .tb-label {font-size:.76rem;letter-spacing:.11em;font-weight:700;color:#2354ac;text-transform:uppercase}
    [data-testid="stMetric"] {border:1px solid #DCE6F3;border-radius:14px;
      padding:14px 18px;background:linear-gradient(115deg,#F3F7FF,#FAFCFF)}
    [data-testid="stMetricValue"] {color:#184795;font-weight:600}
    [data-testid="stSidebar"] {border-right:1px solid #DEE7F4}
    [data-testid="stSidebarUserContent"] {padding-top:2rem}
    .tb-brand {background:linear-gradient(120deg,#102c54,#2055a2);border-radius:16px;padding:20px;color:white}
    .tb-brand strong {font-size:1.32rem;letter-spacing:-.03em}
    .tb-brand small {display:block;color:#d4e5ff;font-size:.81rem;margin-top:3px}
    .tb-brand svg {vertical-align:middle;margin-right:8px}
    [data-testid="stSidebar"] [role=radiogroup] {gap:10px;width:100%}
    [data-testid="stSidebar"] [role=radiogroup] label {box-sizing:border-box;padding:13px 10px;border-radius:12px;width:100%;margin:0;background:#fff;border:1px solid #dfe7f3}
    [data-testid="stSidebar"] [role=radiogroup] label:has(input:checked) {background:#e2ecff;color:#143F98;border-color:#94b4ec;box-shadow:inset 4px 0 #2459c4}
    [data-testid="stSidebar"] [role=radiogroup] label:hover {border-color:#729adf}
    .st-key-takeaway {background:#f3f8ff;border-left:4px solid #3566c2;border-radius:12px;padding:1rem 1.2rem}
    </style>""", unsafe_allow_html=True)
    with st.sidebar:
        st.markdown("""<div class="tb-brand"><svg width="29" height="30" viewBox="0 0 32 32" aria-hidden="true">
        <path d="M3 25V8M29 25V8M1 21H31M3 10Q16 28 29 10" fill="none" stroke="#90d5ff" stroke-width="2.5"/>
        <circle cx="3" cy="8" r="3" fill="white"/><circle cx="29" cy="8" r="3" fill="white"/></svg>
        <strong>TaskBridge IT</strong><small>Career intelligence for IT professionals</small></div>""", unsafe_allow_html=True)
        st.markdown('<div class="tb-label">Your workspace</div>', unsafe_allow_html=True)
        page = st.radio("Workspace", ["Profile", "AI impact", "Career pathways"], key="workspace",
                        captions=["Tell us about your role and skills", "Find tasks AI could help with",
                                  "Compare roles and plan learning"],
                        label_visibility="collapsed")
        st.divider()
        if page == "Profile":
            st.markdown("**:material/person: Your profile**")
            st.caption("Your occupation and skills are used in the other workspaces during this session.")
        elif page == "AI impact":
            st.markdown("**:material/touch_app: Try the task matrix**")
            st.caption("Select a coloured square to see one task, its estimated time share and the evidence behind it.")
        else:
            st.markdown("**:material/school: Start with one skill**")
            st.caption("Double-click a rating, choose 0–4 and update your plan. Unrated skills stay unknown.")
        with st.expander("Data & settings", icon=":material/database:"):
            live = st.toggle("Read from Neon", value=bool(os.getenv("DATABASE_URL")))
            if live and not os.getenv("DATABASE_URL"):
                st.info("No connection configured. Using repository data.")
                live = False
            st.caption("No CV is connected. Ratings stay in this session.")
        st.caption("●  Neon · Read only" if live else "●  Offline · O*NET and ESCO")
    return page, live