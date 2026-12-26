"""
Clean, non-technical workspace header and overview cards.
"""

from __future__ import annotations

import streamlit as st

from utils.storage import list_workspaces
from utils.ui import metric_card, section_header


def render_workspace_header() -> None:
    owner_id = st.session_state.get("owner_id")
    active_id = st.session_state.get("active_workspace_id")
    ws_name = "My Documents"
    if owner_id:
        for ws in list_workspaces(owner_id=owner_id):
            if ws["id"] == active_id:
                ws_name = ws["name"]
                break

    section_header(
        ws_name,
        "Upload your files, ask questions, and create summaries, flashcards, or quizzes.",
    )


def render_document_overview() -> None:
    files = len(st.session_state.get("current_files", []))
    pages = len(st.session_state.get("documents", []))
    ready = st.session_state.get("vector_store") is not None

    col1, col2, col3 = st.columns(3)

    with col1:
        metric_card("Documents", files, "Ready to explore" if files else "Upload a file to begin")

    with col2:
        metric_card("Pages", pages, "Scanned and searchable" if pages else "No pages yet")

    with col3:
        metric_card(
            "Status",
            "Ready" if ready else "Waiting",
            "Private to your session" if ready else "Add a document below",
        )
