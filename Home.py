import streamlit as st

from config import APP_NAME
from utils.session import initialize_session_state
from utils.ui import hero, load_css, render_footer

st.set_page_config(
    page_title=APP_NAME,
    page_icon="📄",
    layout="wide",
)

load_css()
initialize_session_state()

file_count = len(st.session_state.get("current_files", []))
ready = st.session_state.get("vector_store") is not None

hero(workspace_ready=ready, file_count=file_count)

cta_col1, cta_col2, cta_col3 = st.columns([2, 1.4, 2])
with cta_col2:
    st.page_link(
        "pages/1_Documents.py",
        label="Open My Documents →" if ready else "Get Started Free →",
        icon="🚀",
        use_container_width=True,
    )

st.markdown('<div class="section-title">What You Can Do</div>', unsafe_allow_html=True)

features = [
    ("💬", "Ask Anything", "Ask questions in plain English and get clear answers with exact page references."),
    ("📋", "Instant Summaries", "Turn long reports or notes into concise, easy-to-read summaries you can download."),
    ("🎯", "Key Takeaways", "Spot the most important ideas, numbers, and conclusions in seconds."),
    ("🃏", "Study Flashcards", "Flip through interactive study cards, track what you know, and download them anytime."),
    ("📝", "Practice Quizzes", "Test yourself with multiple-choice questions, instant scoring, and helpful explanations."),
    ("⚖️", "Compare Files", "Upload two or more files to quickly see what matches, what differs, and what stands out."),
]

row1 = st.columns(3)
for col, (icon, title, desc) in zip(row1, features[:3]):
    with col:
        st.markdown(
            f"""
            <div class="feature-card">
                <div class="feature-icon">{icon}</div>
                <div class="feature-title">{title}</div>
                <div class="feature-text">{desc}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )

row2 = st.columns(3)
for col, (icon, title, desc) in zip(row2, features[3:]):
    with col:
        st.markdown(
            f"""
            <div class="feature-card">
                <div class="feature-icon">{icon}</div>
                <div class="feature-title">{title}</div>
                <div class="feature-text">{desc}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )

st.markdown('<div class="section-title">3 Simple Steps</div>', unsafe_allow_html=True)

s1, s2, s3 = st.columns(3)
steps = [
    ("1. Upload Your Files", "Drop in PDF, Word, text, Markdown, or CSV files."),
    ("2. Ask or Explore", "Chat naturally, read a summary, or switch to flashcards and quizzes."),
    ("3. Download & Share", "Save your summaries, notes, chat history, or study cards in one click."),
]
for col, (title, desc) in zip((s1, s2, s3), steps):
    with col:
        st.markdown(
            f"""
            <div class="feature-card" style="min-height:130px;">
                <div class="feature-title">{title}</div>
                <div class="feature-text">{desc}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )

render_footer()
