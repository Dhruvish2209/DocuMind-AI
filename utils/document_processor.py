"""
Single source of truth for document ingestion, workspace hydration, and index rebuilding.
"""

from __future__ import annotations

import hashlib
import logging
from pathlib import Path
from typing import Any

import numpy as np
import streamlit as st

from config import MAX_FILES_PER_UPLOAD, MAX_FILE_SIZE_MB
from utils.bm25_store import create_bm25

logger = logging.getLogger(__name__)
from utils.embeddings import get_embeddings
from utils.file_reader import extract_text
from utils.storage import (
    clear_artifacts,
    clear_vector_artifacts,
    delete_document,
    get_next_chunk_id,
    has_document_hash,
    init_db,
    list_documents,
    load_artifacts,
    load_chunks,
    load_messages,
    load_pages,
    load_vector_artifacts,
    save_document,
    save_vector_artifacts,
)
from utils.text_cleaner import clean_text
from utils.text_splitter import split_text
from utils.vector_store import create_vector_store


def _file_sha256(uploaded_file: Any) -> str:
    if hasattr(uploaded_file, "seek"):
        uploaded_file.seek(0)
    data = uploaded_file.read()
    if hasattr(uploaded_file, "seek"):
        uploaded_file.seek(0)
    return hashlib.sha256(data).hexdigest()


def _reset_artifact_state() -> None:
    st.session_state["executive_summary"] = None
    st.session_state["key_points"] = None
    st.session_state["flashcards"] = None
    st.session_state["quiz"] = None
    st.session_state["suggested_questions"] = None
    st.session_state["comparison"] = None
    st.session_state["quiz_submitted"] = False
    st.session_state["flashcard_index"] = 0
    st.session_state["flashcard_flipped"] = False
    st.session_state["flashcard_known"] = set()


def load_workspace_into_session(workspace_id: str) -> None:
    """Hydrate Streamlit session state from persisted SQLite + disk FAISS indexes."""
    init_db()
    docs = list_documents(workspace_id)
    pages = load_pages(workspace_id)
    chunks = load_chunks(workspace_id)
    messages = load_messages(workspace_id)
    artifacts = load_artifacts(workspace_id)

    vector_store = None
    embeddings = None
    bm25 = None

    if chunks:
        vector_store, embeddings = load_vector_artifacts(workspace_id)
        if vector_store is None or embeddings is None or vector_store.ntotal != len(chunks):
            embeddings = get_embeddings([c["text"] for c in chunks])
            vector_store = create_vector_store(embeddings)
            if vector_store is not None:
                save_vector_artifacts(workspace_id, vector_store, embeddings)
        bm25 = create_bm25(chunks)

    st.session_state["active_workspace_id"] = workspace_id
    st.session_state["doc_records"] = docs
    st.session_state["documents"] = pages
    st.session_state["chunks"] = chunks
    st.session_state["embeddings"] = embeddings
    st.session_state["vector_store"] = vector_store
    st.session_state["bm25"] = bm25
    st.session_state["current_files"] = sorted(d["file_name"] for d in docs)
    st.session_state["selected_filter_files"] = []
    st.session_state["messages"] = messages

    _reset_artifact_state()
    st.session_state["executive_summary"] = artifacts.get("executive_summary")
    st.session_state["key_points"] = artifacts.get("key_points")
    st.session_state["flashcards"] = artifacts.get("flashcards")
    st.session_state["quiz"] = artifacts.get("quiz")
    st.session_state["suggested_questions"] = artifacts.get("suggested_questions")
    st.session_state["comparison"] = artifacts.get("comparison")


def rebuild_workspace_indexes(workspace_id: str) -> None:
    """Rebuild FAISS + BM25 indexes from persisted chunks in SQLite."""
    chunks = load_chunks(workspace_id)
    if not chunks:
        clear_vector_artifacts(workspace_id)
        return
    embeddings = get_embeddings([c["text"] for c in chunks])
    vector_store = create_vector_store(embeddings)
    if vector_store is not None:
        save_vector_artifacts(workspace_id, vector_store, embeddings)


def add_documents_to_workspace(
    workspace_id: str,
    uploaded_files: list[Any],
) -> dict[str, Any]:
    """
    Incrementally extract, clean, split, embed, and persist uploaded files.
    Skips duplicate files (by SHA-256) and reports clear warnings/errors.
    """
    init_db()
    added_files: list[str] = []
    skipped_duplicates: list[str] = []
    warnings: list[str] = []
    errors: list[str] = []

    next_chunk_id = get_next_chunk_id(workspace_id)
    new_chunks_all: list[dict[str, Any]] = []

    if len(uploaded_files) > MAX_FILES_PER_UPLOAD:
        errors.append(f"Please upload up to {MAX_FILES_PER_UPLOAD} files at a time.")
        uploaded_files = uploaded_files[:MAX_FILES_PER_UPLOAD]

    max_bytes = MAX_FILE_SIZE_MB * 1024 * 1024

    for uploaded_file in uploaded_files:
        file_name = uploaded_file.name
        try:
            file_size = getattr(uploaded_file, "size", None)
            if file_size is not None and file_size > max_bytes:
                errors.append(f"'{file_name}' is larger than {MAX_FILE_SIZE_MB} MB. Please upload a smaller file.")
                continue

            file_hash = _file_sha256(uploaded_file)
            if has_document_hash(workspace_id, file_hash):
                skipped_duplicates.append(file_name)
                continue

            pages, file_warnings = extract_text(uploaded_file)
            warnings.extend(file_warnings)

            cleaned_pages = clean_text(pages)
            if not cleaned_pages:
                errors.append(f"We couldn't find readable text in '{file_name}'.")
                continue

            chunks = split_text(cleaned_pages, start_id=next_chunk_id)
            if not chunks:
                errors.append(f"We couldn't find readable text in '{file_name}'.")
                continue

            next_chunk_id += len(chunks)
            ext = Path(file_name).suffix.lower().lstrip(".")
            save_document(
                workspace_id=workspace_id,
                file_name=file_name,
                file_hash=file_hash,
                file_type=ext,
                pages=cleaned_pages,
                chunks=chunks,
            )
            new_chunks_all.extend(chunks)
            added_files.append(file_name)
        except Exception as exc:
            logger.exception("Failed to process '%s': %s", file_name, exc)
            errors.append(f"We couldn't read '{file_name}'. Please make sure the file isn't corrupted or password-protected.")

    if added_files:
        # Incrementally append new embeddings to existing index when possible (never encode twice)
        existing_index, existing_emb = load_vector_artifacts(workspace_id)
        all_chunks = load_chunks(workspace_id)

        if (
            existing_emb is not None
            and existing_index is not None
            and existing_emb.ndim == 2
            and existing_emb.shape[0] + len(new_chunks_all) == len(all_chunks)
        ):
            new_embeddings = get_embeddings([c["text"] for c in new_chunks_all])
            combined = np.vstack([existing_emb, new_embeddings]).astype("float32")
            vector_store = create_vector_store(combined)
        else:
            combined = get_embeddings([c["text"] for c in all_chunks])
            vector_store = create_vector_store(combined)

        if vector_store is not None:
            save_vector_artifacts(workspace_id, vector_store, combined)

        # Invalidate cached workspace-level generated artifacts since corpus changed
        clear_artifacts(workspace_id)
        load_workspace_into_session(workspace_id)

    return {
        "added": added_files,
        "skipped": skipped_duplicates,
        "warnings": warnings,
        "errors": errors,
    }


def remove_document_from_workspace(workspace_id: str, document_id: str) -> None:
    """Remove a document from SQLite, rebuild FAISS/BM25, and refresh session state."""
    delete_document(workspace_id, document_id)
    clear_artifacts(workspace_id)
    rebuild_workspace_indexes(workspace_id)
    load_workspace_into_session(workspace_id)
