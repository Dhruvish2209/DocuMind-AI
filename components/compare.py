"""
Friendly side-by-side file comparison view.
"""

from __future__ import annotations

from collections import defaultdict

import streamlit as st

from utils.ai_service import AIServiceError
from utils.compare import compare_documents
from utils.exporter import to_pdf_bytes
from utils.storage import save_artifact
from utils.ui import empty_state


def render_compare() -> None:
    st.header("Compare Files")
    st.caption("See what matches, what differs, and what stands out across your documents.")
    st.divider()

    files = st.session_state.get("current_files", [])
    if len(files) < 2:
        empty_state(
            "Add at least 2 files to compare",
            "Upload another document above to compare them side by side.",
        )
        return

    workspace_id = st.session_state["active_workspace_id"]

    c1, c2 = st.columns([3.5, 1.2])
    with c1:
        selected = st.multiselect(
            "Pick files to compare",
            options=files,
            default=files[: min(len(files), 4)],
            key="compare_docs_select",
        )
    with c2:
        st.write("")
        run_compare = st.button("Compare", type="primary", use_container_width=True, key="run_compare_btn")

    if run_compare:
        if len(selected) < 2:
            st.warning("Please pick at least two files.")
            return

        grouped: dict[str, list[str]] = defaultdict(list)
        for p in st.session_state.get("documents", []):
            if p["file_name"] in selected:
                grouped[p["file_name"]].append(f"[Page {p['page']}]\n{p['text']}")

        doc_texts = {name: "\n\n".join(parts) for name, parts in grouped.items()}

        with st.spinner("Comparing your files..."):
            try:
                comparison = compare_documents(doc_texts)
                st.session_state["comparison"] = comparison
                save_artifact(workspace_id, "comparison", comparison)
            except AIServiceError as exc:
                st.error(str(exc))
                return

    comparison_md = st.session_state.get("comparison")
    if not comparison_md:
        st.info("Choose two or more files above and click **Compare**.")
        return

    st.markdown(comparison_md)
    st.divider()

    d1, d2, _ = st.columns([1.2, 1.2, 3])
    with d1:
        st.download_button(
            "Download PDF",
            data=to_pdf_bytes("File Comparison", comparison_md),
            file_name="documind_comparison.pdf",
            mime="application/pdf",
            use_container_width=True,
            key="dl_cmp_pdf",
        )
    with d2:
        st.download_button(
            "Download Text",
            data=comparison_md,
            file_name="documind_comparison.md",
            mime="text/markdown",
            use_container_width=True,
            key="dl_cmp_md",
        )
