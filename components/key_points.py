"""
Clean, friendly Key Takeaways view with collapsible options and downloads.
"""

from __future__ import annotations

import streamlit as st

from utils.ai_service import AIServiceError
from utils.exporter import to_pdf_bytes
from utils.key_points import generate_key_points
from utils.storage import save_artifact
from utils.ui import empty_state


def render_key_points() -> None:
    st.header("Key Takeaways")
    st.caption("The most important points from your documents at a glance.")
    st.divider()

    if st.session_state.get("vector_store") is None:
        empty_state("Upload a document first", "Add a file above to see key takeaways.")
        return

    workspace_id = st.session_state["active_workspace_id"]

    with st.expander("Customize takeaways", expanded=False):
        c1, c2 = st.columns([2.5, 1.2])
        with c1:
            max_points = st.slider("How many points?", min_value=5, max_value=25, value=12, step=1, key="kp_count")
        with c2:
            st.write("")
            regenerate = st.button("Refresh", type="primary", use_container_width=True, key="regen_kp_btn")

    if st.session_state.get("key_points") is None or regenerate:
        with st.spinner("Finding the key points..."):
            try:
                document_text = "\n\n".join(
                    f"[{p['file_name']} — Page {p['page']}]\n{p['text']}"
                    for p in st.session_state["documents"]
                )
                points = generate_key_points(document_text, max_points=max_points)
                st.session_state["key_points"] = points
                save_artifact(workspace_id, "key_points", points)
            except AIServiceError as exc:
                st.error(str(exc))
                return

    kp_text = st.session_state.get("key_points")
    if not kp_text:
        return

    st.markdown(kp_text)
    st.divider()

    d1, d2, _ = st.columns([1.2, 1.2, 3])
    with d1:
        st.download_button(
            "Download PDF",
            data=to_pdf_bytes("Key Takeaways", kp_text),
            file_name="documind_key_takeaways.pdf",
            mime="application/pdf",
            use_container_width=True,
            key="dl_kp_pdf",
        )
    with d2:
        st.download_button(
            "Download Text",
            data=kp_text,
            file_name="documind_key_takeaways.md",
            mime="text/markdown",
            use_container_width=True,
            key="dl_kp_md",
        )
