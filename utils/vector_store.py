"""
FAISS vector store utilities using cosine similarity (IndexFlatIP on normalized vectors).
Safely filters out -1 padding indices returned when top_k > index.ntotal.
"""

from __future__ import annotations

import faiss
import numpy as np


def create_vector_store(embeddings: np.ndarray) -> faiss.Index | None:
    """Create a FAISS inner-product index from L2-normalized embeddings."""
    arr = np.asarray(embeddings, dtype="float32")
    if arr.size == 0 or arr.ndim != 2:
        return None

    faiss.normalize_L2(arr)
    dimension = arr.shape[1]
    index = faiss.IndexFlatIP(dimension)
    index.add(arr)
    return index


def search_vector_store(
    index: faiss.Index | None,
    query_embedding: np.ndarray,
    top_k: int = 15,
) -> tuple[list[float], list[int]]:
    """
    Search the FAISS index and return only valid (score, index) results.
    Filters out -1 sentinel indices when top_k exceeds available chunks.
    """
    if index is None or index.ntotal == 0:
        return [], []

    k = min(int(top_k), int(index.ntotal))
    if k <= 0:
        return [], []

    q = np.asarray([query_embedding], dtype="float32")
    faiss.normalize_L2(q)
    scores, indices = index.search(q, k)

    valid_scores: list[float] = []
    valid_indices: list[int] = []
    for score, idx in zip(scores[0], indices[0]):
        idx_int = int(idx)
        if 0 <= idx_int < index.ntotal:
            valid_scores.append(float(score))
            valid_indices.append(idx_int)

    return valid_scores, valid_indices
