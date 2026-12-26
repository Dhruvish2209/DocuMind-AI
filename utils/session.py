"""
Streamlit session state initialization with per-visitor private notebook isolation.
"""

from __future__ import annotations

import uuid

import streamlit as st

from config import MULTI_USER_MODE
from utils.document_processor import load_workspace_into_session
from utils.storage import DEFAULT_OWNER_ID, ensure_owner_workspace

DEFAULT_SESSION_STATE = {
    "owner_id": None,
    "workspace_hydrated": False,
    "active_workspace_id": None,
    "doc_records": [],
    "chunks": [],
    "embeddings": None,
    "vector_store": None,
    "bm25": None,
    "documents": [],
    "current_files": [],
    "selected_filter_files": [],
    "messages": [],
    "executive_summary": None,
    "key_points": None,
    "flashcards": None,
    "quiz": None,
    "suggested_questions": None,
    "comparison": None,
    "quiz_submitted": False,
    "flashcard_index": 0,
    "flashcard_flipped": False,
    "flashcard_known": set(),
    "pending_tool": None,
    "pending_question": None,
    "upload_feedback": None,
    "sidebar_feature_selector": "Chat",
}


def initialize_session_state() -> None:
    """Initialize defaults and hydrate this visitor's private notebook."""
    for key, value in DEFAULT_SESSION_STATE.items():
        if key not in st.session_state:
            if isinstance(value, (list, dict, set)):
                st.session_state[key] = value.copy()
            else:
                st.session_state[key] = value

    if not st.session_state["owner_id"]:
        st.session_state["owner_id"] = (
            f"user_{uuid.uuid4().hex[:16]}" if MULTI_USER_MODE else DEFAULT_OWNER_ID
        )

    if not st.session_state["workspace_hydrated"]:
        ws = ensure_owner_workspace(st.session_state["owner_id"])
        load_workspace_into_session(ws["id"])
        st.session_state["workspace_hydrated"] = True
