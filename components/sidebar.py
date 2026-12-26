"""
User-friendly sidebar with private notebook switcher, clean tool navigation,
document scope selector, and privacy controls.
"""

from __future__ import annotations

import streamlit as st

from config import APP_NAME, MULTI_USER_MODE
from utils.document_processor import load_workspace_into_session
from utils.storage import (
    clear_owner_data,
    create_workspace,
    delete_workspace,
    ensure_owner_workspace,
    list_workspaces,
)

TOOLS = [
    "Chat",
    "Executive Summary",
    "Key Takeaways",
    "Flashcards",
    "Quiz Generator",
    "Suggested Questions",
    "Compare Documents",
]

TOOL_LABELS = {
    "Chat": "💬 Ask Questions",
    "Executive Summary": "📋 Summary",
    "Key Takeaways": "🎯 Key Takeaways",
    "Flashcards": "🃏 Flashcards",
    "Quiz Generator": "📝 Practice Quiz",
    "Suggested Questions": "💡 Ideas to Ask",
    "Compare Documents": "⚖️ Compare Files",
}


def render_sidebar() -> str:
    owner_id = st.session_state["owner_id"]

    # Apply programmatic navigation BEFORE creating the radio widget
    pending_tool = st.session_state.get("pending_tool")
    if pending_tool and pending_tool in TOOLS:
        st.session_state["sidebar_feature_selector"] = pending_tool
        st.session_state["pending_tool"] = None

    st.markdown(f"## 📄 {APP_NAME}")
    st.caption("Your private document assistant")

    # ---------------------------------
    # Notebooks (isolated per user)
    # ---------------------------------
    st.divider()
    st.subheader("Notebooks")

    workspaces = list_workspaces(owner_id=owner_id)
    if not workspaces:
        ensure_owner_workspace(owner_id=owner_id)
        workspaces = list_workspaces(owner_id=owner_id)

    ws_ids = [w["id"] for w in workspaces]
    ws_labels = {
        w["id"]: f"{w['name']} ({w['doc_count']})" if w["doc_count"] else w["name"]
        for w in workspaces
    }

    active_id = st.session_state.get("active_workspace_id")
    if active_id not in ws_ids:
        active_id = ws_ids[0]
        load_workspace_into_session(active_id)

    selected_ws_id = st.selectbox(
        "Active notebook",
        options=ws_ids,
        index=ws_ids.index(active_id),
        format_func=lambda wid: ws_labels.get(wid, wid),
        label_visibility="collapsed",
        key="workspace_selector",
    )

    if selected_ws_id != active_id:
        load_workspace_into_session(selected_ws_id)
        st.rerun()

    with st.expander("Add or remove notebook", expanded=False):
        new_ws_name = st.text_input(
            "Notebook name",
            placeholder="e.g. Exam Notes",
            key="new_ws_input",
        )
        if st.button("Create Notebook", use_container_width=True, key="create_ws_btn"):
            try:
                created = create_workspace(new_ws_name, owner_id=owner_id)
                load_workspace_into_session(created["id"])
                st.toast(f"Created '{created['name']}'", icon="✅")
                st.rerun()
            except Exception as exc:
                st.error(str(exc))

        if len(workspaces) > 1:
            if st.button("Delete Current Notebook", use_container_width=True, key="delete_ws_btn"):
                try:
                    delete_workspace(active_id, owner_id=owner_id)
                    remaining = list_workspaces(owner_id=owner_id)
                    load_workspace_into_session(remaining[0]["id"])
                    st.toast("Notebook deleted.", icon="🗑️")
                    st.rerun()
                except Exception as exc:
                    st.error(str(exc))

    # ---------------------------------
    # Tools Navigation
    # ---------------------------------
    st.divider()
    st.subheader("Tools")

    selected_tool = st.radio(
        "Choose a tool",
        TOOLS,
        format_func=lambda t: TOOL_LABELS.get(t, t),
        label_visibility="collapsed",
        key="sidebar_feature_selector",
    )

    # ---------------------------------
    # Optional file filter for Chat
    # ---------------------------------
    files = st.session_state.get("current_files", [])
    if len(files) > 1 and selected_tool == "Chat":
        st.divider()
        st.subheader("Focus On")
        valid_defaults = [
            f for f in st.session_state.get("selected_filter_files", []) if f in files
        ]
        chosen = st.multiselect(
            "Pick specific files",
            options=files,
            default=valid_defaults,
            placeholder="All uploaded files",
            label_visibility="collapsed",
            key="doc_scope_multiselect",
        )
        st.session_state["selected_filter_files"] = chosen

    # ---------------------------------
    # Uploaded Files List (clean, no internals)
    # ---------------------------------
    st.divider()
    st.subheader("Your Files")

    doc_records = st.session_state.get("doc_records", [])
    if doc_records:
        for doc in doc_records:
            p = doc["page_count"]
            page_word = "page" if p == 1 else "pages"
            st.caption(f"• **{doc['file_name']}** ({p} {page_word})")
    else:
        st.caption("No files added yet.")

    # ---------------------------------
    # Privacy & Clear Data
    # ---------------------------------
    st.divider()
    if MULTI_USER_MODE:
        st.caption("🔒 Private session — only you can see your files and chats.")
    if doc_records or st.session_state.get("messages"):
        if st.button("Clear All My Data", use_container_width=True, key="clear_all_data_btn"):
            clear_owner_data(owner_id)
            fresh = ensure_owner_workspace(owner_id=owner_id)
            load_workspace_into_session(fresh["id"])
            st.toast("All your files and chats have been cleared.", icon="🧹")
            st.rerun()

    return selected_tool
