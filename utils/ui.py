import html
import streamlit as st

from config import APP_NAME, CSS_PATH


def load_css() -> None:
    """Load the global stylesheet safely regardless of working directory."""
    if CSS_PATH.exists():
        css = CSS_PATH.read_text(encoding="utf-8")
        st.markdown(f"<style>{css}</style>", unsafe_allow_html=True)


def hero(workspace_ready: bool = False, file_count: int = 0) -> None:
    """Render the welcoming application hero section."""
    status_html = ""
    if workspace_ready and file_count > 0:
        word = "document" if file_count == 1 else "documents"
        label = f"Ready — {file_count} {word} loaded"
        status_html = f'<div style="margin-top:16px;"><span class="status-pill">{html.escape(label)}</span></div>'

    st.markdown(
        f"""
        <div class="hero">
            <div class="hero-badge">Your AI Document Assistant</div>
            <div class="hero-title">{html.escape(APP_NAME)}</div>
            <div class="hero-subtitle">
                Upload any PDF, Word file, text note, or spreadsheet and get instant answers,
                clear summaries, study flashcards, practice quizzes, and side-by-side comparisons.
            </div>
            {status_html}
        </div>
        """,
        unsafe_allow_html=True,
    )


def section_header(title: str, subtitle: str | None = None) -> None:
    """Render a reusable section header."""
    st.markdown(f"## {title}")
    if subtitle:
        st.caption(subtitle)


def metric_card(title: str, value: str | int, subtitle: str) -> None:
    """Render a reusable metric card."""
    st.markdown(
        f"""
        <div class="metric-card">
            <div class="metric-title">{html.escape(str(title))}</div>
            <div class="metric-value">{html.escape(str(value))}</div>
            <div class="metric-subtitle">{html.escape(str(subtitle))}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def citation_pills(sources: list[dict]) -> None:
    """Render friendly deduplicated source page badges."""
    if not sources:
        return
    pills = "".join(
        f'<span class="citation-pill">{html.escape(str(s["file_name"]))} · p.{html.escape(str(s["page"]))}</span>'
        for s in sources
    )
    st.markdown(
        f'<div class="citation-row"><span style="color:#94A3B8;font-size:0.76rem;margin-right:4px;align-self:center;">Sources:</span>{pills}</div>',
        unsafe_allow_html=True,
    )


def empty_state(title: str, subtitle: str) -> None:
    """Render a friendly dashed empty state panel."""
    st.markdown(
        f"""
        <div class="empty-state">
            <div class="empty-state-title">{html.escape(title)}</div>
            <div>{html.escape(subtitle)}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_footer() -> None:
    """Render a clean, minimal product footer."""
    st.markdown(
        f'<div class="footer">{html.escape(APP_NAME)} · Simple, private answers from your documents</div>',
        unsafe_allow_html=True,
    )
