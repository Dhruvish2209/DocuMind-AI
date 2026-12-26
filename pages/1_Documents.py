import streamlit as st

from components.ai_tools import render_ai_tool
from components.sidebar import render_sidebar
from components.uploader import render_uploader
from components.workspace import render_document_overview, render_workspace_header
from config import APP_NAME
from utils.session import initialize_session_state
from utils.ui import load_css, render_footer

st.set_page_config(
    page_title=f"{APP_NAME}",
    page_icon="📄",
    layout="wide",
)

load_css()
initialize_session_state()

with st.sidebar:
    selected_tool = render_sidebar()

render_workspace_header()
render_document_overview()

st.write("")
render_uploader()

st.divider()
render_ai_tool(selected_tool)

render_footer()
