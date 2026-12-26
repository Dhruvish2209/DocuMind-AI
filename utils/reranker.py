"""
Cross-Encoder reranker with lazy Streamlit resource caching and graceful fallback.
"""

from __future__ import annotations

from typing import Any

import streamlit as st
from sentence_transformers import CrossEncoder

from config import RERANKER_MODEL


@st.cache_resource(show_spinner="Preparing your workspace...")
def get_reranker() -> CrossEncoder | None:
    try:
        return CrossEncoder(RERANKER_MODEL, local_files_only=True)
    except Exception:
        try:
            return CrossEncoder(RERANKER_MODEL)
        except Exception:
            return None


def rerank_chunks(
    question: str,
    chunks: list[dict[str, Any]],
    top_k: int = 5,
) -> list[dict[str, Any]]:
    """
    Re-rank retrieved candidate chunks using a Cross-Encoder.
    Falls back cleanly to original RRF ordering if the model is unavailable.
    """
    if not chunks:
        return []

    reranker = get_reranker()
    if reranker is None:
        return chunks[:top_k]

    try:
        pairs = [(question, chunk["text"]) for chunk in chunks]
        scores = reranker.predict(pairs)
        ranked = sorted(
            zip(chunks, scores),
            key=lambda x: float(x[1]),
            reverse=True,
        )
        results = []
        for chunk, score in ranked[:top_k]:
            item = dict(chunk)
            item["rerank_score"] = round(float(score), 4)
            results.append(item)
        return results
    except Exception:
        return chunks[:top_k]
