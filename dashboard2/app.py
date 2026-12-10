import streamlit as st
from dotenv import load_dotenv
from dashboard2.page import render_dashboard2

load_dotenv()
st.set_page_config(page_title='TaskBridge IT — Learning Path', page_icon='🎓', layout='wide')
render_dashboard2()
