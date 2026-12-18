from pathlib import Path
from dotenv import load_dotenv
import streamlit as st
from ui import shell

load_dotenv(Path(__file__).with_name(".env"))
page, live = shell()
if page == "Profile":
    from profile_form.page import render_profile
    render_profile(live)
elif page == "AI impact":
    from dashboard1.page import render_dashboard1
    render_dashboard1(live)
else:
    from dashboard2.page import render_dashboard2
    render_dashboard2(live)

from ui import scroll_top_on_page_change
scroll_top_on_page_change(page)
