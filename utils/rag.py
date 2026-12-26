"""
Context builder for grounded RAG generation with citation labels and debug metadata.
"""

from __future__ import annotations

from typing import Any

from utils.retriever import retrieve_chunks


def retrieve_context(
    question: str,
    index: Any,
    bm25: Any,
    chunks: list[dict[str, Any]],
    selected_files: list[str] | None = None,
) -> tuple[str, list[dict[str, Any]], list[dict[str, Any]]]:
    """
    Build citation-tagged context from hybrid retrieval.

    Returns:
        (context_text, unique_sources, retrieval_debug)
    """
    result = retrieve_chunks(
        question=question,
        index=index,
        bm25=bm25,
        chunks=chunks,
        selected_files=selected_files,
    )

    retrieved_chunks = result["chunks"]
    if not retrieved_chunks:
        return "", [], []

    context_parts: list[str] = []
    sources: list[dict[str, Any]] = []
    retrieval_debug: list[dict[str, Any]] = []
    seen_sources: set[tuple[str, int]] = set()

    for idx, chunk in enumerate(retrieved_chunks, start=1):
        file_name = chunk["file_name"]
        page = int(chunk["page"])

        context_parts.append(
            f"[Source {idx}: {file_name}, Page {page}]\n{chunk['text']}"
        )

        source_key = (file_name, page)
        if source_key not in seen_sources:
            sources.append({"file_name": file_name, "page": page})
            seen_sources.add(source_key)

        retrieval_debug.append(
            {
                "source_num": idx,
                "file_name": file_name,
                "page": page,
                "rrf_score": chunk.get("rrf_score"),
                "rerank_score": chunk.get("rerank_score"),
                "preview": chunk["text"][:320],
            }
        )

    return "\n\n---\n\n".join(context_parts), sources, retrieval_debug
