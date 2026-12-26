"""
Hybrid retrieval pipeline:
FAISS (cosine similarity) + BM25 (keyword) -> RRF -> Cross-Encoder Rerank.
Supports optional file-name filtering for multi-document scoping.
"""

from __future__ import annotations

from typing import Any

from config import RERANK_TOP_K, RETRIEVE_TOP_K
from utils.bm25_store import search_bm25
from utils.embeddings import get_embeddings
from utils.rank_fusion import reciprocal_rank_fusion
from utils.reranker import rerank_chunks
from utils.vector_store import search_vector_store


def retrieve_chunks(
    question: str,
    index: Any,
    bm25: Any,
    chunks: list[dict[str, Any]],
    retrieve_top_k: int = RETRIEVE_TOP_K,
    rerank_top_k: int = RERANK_TOP_K,
    selected_files: list[str] | None = None,
) -> dict[str, Any]:
    """Retrieve and rerank the top chunks relevant to a question."""
    if not chunks or index is None:
        return {"chunks": [], "faiss_indices": [], "distances": []}

    allowed_indices: set[int] | None = None
    if selected_files:
        file_set = set(selected_files)
        allowed_indices = {
            i for i, c in enumerate(chunks) if c.get("file_name") in file_set
        }
        if not allowed_indices:
            return {"chunks": [], "faiss_indices": [], "distances": []}

    # Expand search pool when filtering so enough matching candidates survive
    search_k = len(chunks) if allowed_indices is not None else retrieve_top_k

    query_embedding = get_embeddings([question])[0]
    faiss_scores, faiss_indices = search_vector_store(
        index=index,
        query_embedding=query_embedding,
        top_k=search_k,
    )

    if allowed_indices is not None:
        filtered_pairs = [
            (s, i) for s, i in zip(faiss_scores, faiss_indices) if i in allowed_indices
        ][:retrieve_top_k]
        faiss_scores = [p[0] for p in filtered_pairs]
        faiss_indices = [p[1] for p in filtered_pairs]

    bm25_results = search_bm25(
        bm25=bm25,
        query=question,
        top_k=retrieve_top_k,
        allowed_indices=allowed_indices,
    )

    fused = reciprocal_rank_fusion(
        faiss_indices=faiss_indices,
        bm25_results=bm25_results,
        valid_count=len(chunks),
    )

    candidates: list[dict[str, Any]] = []
    for idx, rrf_score in fused[:retrieve_top_k]:
        item = dict(chunks[idx])
        item["rrf_score"] = round(float(rrf_score), 4)
        candidates.append(item)

    reranked_chunks = rerank_chunks(
        question=question,
        chunks=candidates,
        top_k=rerank_top_k,
    )

    return {
        "chunks": reranked_chunks,
        "faiss_indices": faiss_indices,
        "distances": faiss_scores,
    }
