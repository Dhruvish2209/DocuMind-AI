"""
Reciprocal Rank Fusion (RRF) combining dense FAISS and sparse BM25 rankings.
Filters out invalid negative indices and preserves fused scores.
"""

from __future__ import annotations

from collections import defaultdict

from config import RRF_K


def reciprocal_rank_fusion(
    faiss_indices: list[int],
    bm25_results: list[tuple[int, float]],
    k: int = RRF_K,
    valid_count: int | None = None,
) -> list[tuple[int, float]]:
    """
    Combine FAISS and BM25 rankings using Reciprocal Rank Fusion.

    Args:
        faiss_indices: Ranked list of valid chunk indices from vector search.
        bm25_results: Ranked list of (chunk_index, score) tuples from BM25.
        k: RRF smoothing constant.
        valid_count: Optional upper bound on valid chunk indices.

    Returns:
        List of (chunk_index, rrf_score) sorted descending by rrf_score.
    """
    scores: dict[int, float] = defaultdict(float)

    def _is_valid(idx: int) -> bool:
        if idx < 0:
            return False
        if valid_count is not None and idx >= valid_count:
            return False
        return True

    for rank, chunk_index in enumerate(faiss_indices, start=1):
        idx = int(chunk_index)
        if _is_valid(idx):
            scores[idx] += 1.0 / (k + rank)

    for rank, (chunk_index, _) in enumerate(bm25_results, start=1):
        idx = int(chunk_index)
        if _is_valid(idx):
            scores[idx] += 1.0 / (k + rank)

    return sorted(scores.items(), key=lambda item: item[1], reverse=True)
