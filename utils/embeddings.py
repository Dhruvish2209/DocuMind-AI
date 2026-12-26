"""
Embedding utilities using a lazily cached SentenceTransformer model.
Returns L2-normalized float32 vectors for cosine-similarity search with FAISS.
"""

from __future__ import annotations

import numpy as np
import streamlit as st
from sentence_transformers import SentenceTransformer

from config import EMBEDDING_MODEL


@st.cache_resource(show_spinner="Preparing your workspace...")
def get_embedding_model() -> SentenceTransformer:
    try:
        return SentenceTransformer(EMBEDDING_MODEL, local_files_only=True)
    except Exception:
        return SentenceTransformer(EMBEDDING_MODEL)


def get_embeddings(texts: list[str]) -> np.ndarray:
    """Convert a list of texts into L2-normalized float32 embedding vectors."""
    if not texts:
        return np.empty((0, 0), dtype="float32")

    model = get_embedding_model()
    vectors = model.encode(
        texts,
        normalize_embeddings=True,
        show_progress_bar=False,
    )
    return np.asarray(vectors, dtype="float32")
