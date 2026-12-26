"""
Simple, friendly document uploader and file manager.
All internal processing details remain hidden behind a clean progress indicator.
"""

from __future__ import annotations

import streamlit as st

from config import MAX_FILE_SIZE_MB, SUPPORTED_EXTENSIONS
from utils.document_processor import (
    add_documents_to_workspace,
    remove_document_from_workspace,
)
from utils.ui import section_header


def _show_upload_feedback() -> None:
    feedback = st.session_state.get("upload_feedback")
    if not feedback:
        return

    if feedback.get("added"):
        count = len(feedback["added"])
        word = "file is" if count == 1 else "files are"
        st.success(f"Done! {count} {word} ready to explore.")
    if feedback.get("skipped"):
        st.info(f"Already added: {', '.join(feedback['skipped'])}")
    for warn in feedback.get("warnings", []):
        st.warning(warn)
    for err in feedback.get("errors", []):
        st.error(err)

    st.session_state["upload_feedback"] = None


def render_uploader() -> None:
    workspace_id = st.session_state.get("active_workspace_id")
    if not workspace_id:
        return

    _show_upload_feedback()

    doc_records = st.session_state.get("doc_records", [])
    expanded_by_default = len(doc_records) == 0

    with st.expander(
        "📤 Upload or manage files",
        expanded=expanded_by_default,
    ):
        ext_label = ", ".join(e.upper() for e in SUPPORTED_EXTENSIONS)
        section_header(
            "Add Your Files",
            f"Supports {ext_label} (up to {MAX_FILE_SIZE_MB} MB each).",
        )

        uploader_version = st.session_state.get("uploader_version", 0)
        uploaded_files = st.file_uploader(
            "Choose files",
            type=SUPPORTED_EXTENSIONS,
            accept_multiple_files=True,
            label_visibility="collapsed",
            key=f"doc_uploader_{uploader_version}",
        )

        if uploaded_files:
            count = len(uploaded_files)
            word = "file" if count == 1 else "files"
            if st.button(
                f"Upload {count} {word}",
                type="primary",
                use_container_width=True,
                key="process_docs_btn",
            ):
                with st.spinner("Reading your documents... This only takes a moment."):
                    result = add_documents_to_workspace(workspace_id, uploaded_files)
                st.session_state["upload_feedback"] = result
                st.session_state["uploader_version"] = uploader_version + 1
                st.rerun()

        if doc_records:
            st.divider()
            st.markdown("### Uploaded Files")
            for doc in doc_records:
                c1, c2 = st.columns([5, 1])
                with c1:
                    p = doc["page_count"]
                    page_word = "page" if p == 1 else "pages"
                    st.markdown(f"**{doc['file_name']}** · {p} {page_word}")
                with c2:
                    if st.button(
                        "Remove",
                        key=f"rm_doc_{doc['id']}",
                        use_container_width=True,
                    ):
                        with st.spinner("Removing file..."):
                            remove_document_from_workspace(workspace_id, doc["id"])
                        st.toast(f"Removed '{doc['file_name']}'", icon="🗑️")
                        st.rerun()
