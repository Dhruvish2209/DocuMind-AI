"""
Clickable question ideas that jump straight into Ask Questions.
"""

from __future__ import annotations

import streamlit as st

from config import DEFAULT_SUGGESTED_QUESTIONS
from utils.ai_service import AIServiceError
from utils.storage import save_artifact
from utils.suggested_questions import generate_suggested_questions
from utils.ui import empty_state


def render_suggested_questions() -> None:
    st.header("Ideas to Ask")
    st.caption("Click any question below to get an instant answer.")
    st.divider()

    if st.session_state.get("vector_store") is None:
        empty_state("Upload a document first", "Add a file above to see suggested questions.")
        return

    workspace_id = st.session_state["active_workspace_id"]

    with st.expander("Customize ideas", expanded=False):
        c1, c2 = st.columns([2.5, 1.2])
        with c1:
            count = st.slider("How many questions?", min_value=4, max_value=15, value=DEFAULT_SUGGESTED_QUESTIONS, step=1, key="sq_count")
        with c2:
            st.write("")
            regenerate = st.button("Refresh", type="primary", use_container_width=True, key="regen_sq_btn")

    if st.session_state.get("suggested_questions") is None or regenerate:
        with st.spinner("Thinking of helpful questions..."):
            try:
                document_text = "\n\n".join(
                    f"[{p['file_name']} — Page {p['page']}]\n{p['text']}"
                    for p in st.session_state["documents"]
                )
                questions = generate_suggested_questions(document_text, count=count)
                st.session_state["suggested_questions"] = questions
                save_artifact(workspace_id, "suggested_questions", questions)
            except AIServiceError as exc:
                st.error(str(exc))
                return

    questions = st.session_state.get("suggested_questions") or []
    if not questions:
        st.warning("We couldn't generate suggestions right now. Try clicking Refresh inside Customize ideas.")
        return

    for idx, q in enumerate(questions):
        col_q, col_btn = st.columns([5, 1.3])
        with col_q:
            st.markdown(f"**{idx + 1}.** {q}")
        with col_btn:
            if st.button("Ask This →", key=f"ask_sq_{idx}", use_container_width=True):
                st.session_state["pending_question"] = q
                st.session_state["pending_tool"] = "Chat"
                st.rerun()
        st.divider()
