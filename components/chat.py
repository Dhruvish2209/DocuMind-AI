"""
Clean, user-friendly document chat with streaming answers, simple source page badges,
starter prompts, and one-click downloads. All internal search/ranking details stay hidden.
"""

from __future__ import annotations

import logging

import streamlit as st

from config import ENABLE_QUERY_REWRITE, MAX_CHAT_HISTORY
from utils.ai_service import AIServiceError, ask_gemini_stream, rewrite_query
from utils.exporter import chat_to_markdown, to_pdf_bytes
from utils.rag import retrieve_context
from utils.storage import append_message, clear_messages
from utils.ui import citation_pills, empty_state

logger = logging.getLogger(__name__)

STARTER_PROMPTS = [
    "What is this document about?",
    "Give me the main points in simple words",
    "List the key dates, numbers, or facts",
]


def _format_history(messages: list[dict], limit: int = MAX_CHAT_HISTORY) -> str:
    recent = messages[-limit:]
    return "\n\n".join(
        f"{'User' if m['role'] == 'user' else 'Assistant'}: {m['content']}"
        for m in recent
    )


def render_chat() -> None:
    workspace_id = st.session_state.get("active_workspace_id")
    if st.session_state.get("vector_store") is None:
        empty_state(
            "Upload a document to start chatting",
            "Once your file is added above, you can ask any question right here.",
        )
        return

    messages = st.session_state.get("messages", [])

    # Clean top bar
    ctrl1, ctrl2, ctrl3 = st.columns([4.2, 1.3, 1.2])
    with ctrl1:
        filter_files = st.session_state.get("selected_filter_files", [])
        if filter_files:
            st.caption(f"Answering from: **{', '.join(filter_files)}**")
        else:
            st.caption("Ask anything about your uploaded files.")
    with ctrl2:
        if messages:
            md_text = chat_to_markdown(messages, title="DocuMind AI Chat")
            st.download_button(
                "Download",
                data=md_text,
                file_name="documind_chat.md",
                mime="text/markdown",
                use_container_width=True,
                key="export_chat_md",
            )
    with ctrl3:
        if messages and st.button("Clear Chat", use_container_width=True, key="clear_chat_btn"):
            clear_messages(workspace_id)
            st.session_state["messages"] = []
            st.rerun()

    if messages:
        with st.expander("Save conversation as PDF", expanded=False):
            pdf_bytes = to_pdf_bytes(
                "DocuMind AI Conversation",
                chat_to_markdown(messages, title="Conversation"),
            )
            st.download_button(
                "Download PDF",
                data=pdf_bytes,
                file_name="documind_chat.pdf",
                mime="application/pdf",
                key="export_chat_pdf",
            )

    # Helpful starter buttons when the chat is empty
    if not messages:
        st.write("")
        st.caption("Try asking:")
        s_cols = st.columns(len(STARTER_PROMPTS))
        for idx, (col, prompt_text) in enumerate(zip(s_cols, STARTER_PROMPTS)):
            with col:
                if st.button(prompt_text, use_container_width=True, key=f"starter_{idx}"):
                    st.session_state["pending_question"] = prompt_text
                    st.rerun()

    # Render history (friendly source badges only — no internal debug/scores)
    for message in messages:
        with st.chat_message(message["role"]):
            st.markdown(message["content"])
            if message["role"] == "assistant":
                citation_pills(message.get("sources") or [])

    # Accept input from chat box OR clicked prompt
    pending_q = st.session_state.pop("pending_question", None)
    user_input = st.chat_input("Ask a question about your documents...")
    question = pending_q or user_input
    if not question:
        return

    prior_history = _format_history(st.session_state["messages"])

    user_msg = {"role": "user", "content": question, "sources": [], "debug": []}
    st.session_state["messages"].append(user_msg)
    append_message(workspace_id, "user", question)

    with st.chat_message("user"):
        st.markdown(question)

    with st.chat_message("assistant"):
        sources: list[dict] = []
        answer = ""
        error_occurred = False

        try:
            with st.spinner("Thinking..."):
                search_query = (
                    rewrite_query(question, prior_history)
                    if (ENABLE_QUERY_REWRITE and prior_history)
                    else question
                )
                context, sources, _ = retrieve_context(
                    question=search_query,
                    index=st.session_state["vector_store"],
                    bm25=st.session_state["bm25"],
                    chunks=st.session_state["chunks"],
                    selected_files=filter_files or None,
                )

            if context.strip():
                with st.spinner("Writing answer..."):
                    stream = ask_gemini_stream(
                        context=context,
                        question=question,
                        chat_history=prior_history,
                    )
                    first_chunk = next(stream, "")

                def _chained_stream():
                    if first_chunk:
                        yield first_chunk
                    yield from stream

                answer = st.write_stream(_chained_stream())
                if not answer or not str(answer).strip():
                    answer = "Sorry, I couldn't generate an answer just now. Please try asking again."
                    st.warning(answer)
                else:
                    answer = str(answer)
            else:
                answer = (
                    "I couldn't find an answer to that in your uploaded files. "
                    "Try asking in a different way."
                )
                st.markdown(answer)

            citation_pills(sources)

        except AIServiceError as exc:
            error_occurred = True
            answer = str(exc)
            st.error(answer)
        except Exception as exc:
            error_occurred = True
            logger.exception("Unexpected chat error: %s", exc)
            answer = "Something went wrong while answering your question. Please try again."
            st.error(answer)

    if not error_occurred:
        assistant_msg = {
            "role": "assistant",
            "content": answer,
            "sources": sources,
            "debug": [],
        }
        st.session_state["messages"].append(assistant_msg)
        append_message(workspace_id, "assistant", answer, sources=sources)
    else:
        assistant_msg = {
            "role": "assistant",
            "content": answer,
            "sources": [],
            "debug": [],
        }
        st.session_state["messages"].append(assistant_msg)
        append_message(workspace_id, "assistant", answer, sources=[])

    st.rerun()
