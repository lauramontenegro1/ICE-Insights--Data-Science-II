import streamlit as st
from dotenv import load_dotenv
from dashboard1.page import render_dashboard1

load_dotenv()
st.set_page_config(page_title='TaskBridge IT — Dashboard 1', page_icon='📊', layout='wide')
# The production-facing page always reads actual occupational records from Neon.
render_dashboard1()
