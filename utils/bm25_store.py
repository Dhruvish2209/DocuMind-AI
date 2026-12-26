"""
BM25 keyword index with regex tokenization and optional document filtering.
"""

from __future__ import annotations

import re
from typing import Any

from rank_bm25 import BM25Okapi

_TOKEN_RE = re.compile(r"[a-zA-Z0-9_]+")


def _tokenize(text: str) -> list[str]:
    return _TOKEN_RE.findall(text.lower())


def create_bm25(chunks: list[dict[str, Any]]) -> BM25Okapi | None:
    """Build a BM25Okapi index from chunks; returns None if corpus is empty."""
    if not chunks:
        return None
    corpus = [_tokenize(chunk["text"]) for chunk in chunks]
    if not any(corpus):
        return None
    return BM25Okapi(corpus)


def search_bm25(
    bm25: BM25Okapi | None,
    query: str,
    top_k: int = 15,
    allowed_indices: set[int] | None = None,
) -> list[tuple[int, float]]:
    """
    Search BM25 index and return [(chunk_index, score), ...] sorted descending.
    Optionally restrict results to allowed_indices for multi-document filtering.
    """
    if bm25 is None:
        return []

    tokens = _tokenize(query)
    if not tokens:
        return []

    scores = bm25.get_scores(tokens)
    candidates = [
        (idx, float(score))
        for idx, score in enumerate(scores)
        if score > 0 and (allowed_indices is None or idx in allowed_indices)
    ]
    candidates.sort(key=lambda x: x[1], reverse=True)
    return candidates[:top_k]
