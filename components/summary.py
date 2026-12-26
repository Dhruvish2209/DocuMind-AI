"""
Clean, friendly Summary view with collapsible options and one-click downloads.
"""

from __future__ import annotations

import streamlit as st

from config import SUMMARY_LENGTH
from utils.ai_service import AIServiceError
from utils.exporter import to_pdf_bytes
from utils.storage import save_artifact
from utils.summary import STYLE_GUIDES, generate_summary
from utils.ui import empty_state


def render_summary() -> None:
    st.header("Summary")
    st.caption("A clear, easy-to-read overview of your uploaded documents.")
    st.divider()

    if st.session_state.get("vector_store") is None:
        empty_state("Upload a document first", "Add a file above to create a summary.")
        return

    workspace_id = st.session_state["active_workspace_id"]

    with st.expander("Customize summary", expanded=False):
        c1, c2, c3 = st.columns([1.6, 1.8, 1.2])
        with c1:
            style = st.selectbox("Style", list(STYLE_GUIDES.keys()), key="summary_style")
        with c2:
            target_words = st.slider(
                "Approximate length (words)",
                min_value=100,
                max_value=800,
                value=SUMMARY_LENGTH,
                step=50,
                key="summary_words",
            )
        with c3:
            st.write("")
            regenerate = st.button("Create New Summary", type="primary", use_container_width=True, key="regen_summary_btn")

    if st.session_state.get("executive_summary") is None or regenerate:
        with st.spinner("Creating your summary..."):
            try:
                document_text = "\n\n".join(
                    f"[{p['file_name']} — Page {p['page']}]\n{p['text']}"
                    for p in st.session_state["documents"]
                )
                summary = generate_summary(document_text, style=style, target_words=target_words)
                st.session_state["executive_summary"] = summary
                save_artifact(workspace_id, "executive_summary", summary)
            except AIServiceError as exc:
                st.error(str(exc))
                return

    summary_text = st.session_state.get("executive_summary")
    if not summary_text:
        return

    st.markdown(summary_text)
    st.divider()

    d1, d2, _ = st.columns([1.2, 1.2, 3])
    with d1:
        st.download_button(
            "Download PDF",
            data=to_pdf_bytes("Summary", summary_text),
            file_name="documind_summary.pdf",
            mime="application/pdf",
            use_container_width=True,
            key="dl_summary_pdf",
        )
    with d2:
        st.download_button(
            "Download Text",
            data=summary_text,
            file_name="documind_summary.md",
            mime="text/markdown",
            use_container_width=True,
            key="dl_summary_md",
        )
