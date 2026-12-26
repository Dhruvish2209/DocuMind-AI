"""
Chunk splitting with globally unique chunk IDs and preserved metadata.
"""

from __future__ import annotations

from typing import Any

from langchain_text_splitters import RecursiveCharacterTextSplitter

from config import CHUNK_OVERLAP, CHUNK_SIZE


def split_text(
    pages: list[dict[str, Any]],
    chunk_size: int = CHUNK_SIZE,
    chunk_overlap: int = CHUNK_OVERLAP,
    start_id: int = 0,
) -> list[dict[str, Any]]:
    """
    Split cleaned pages into overlapping chunks while preserving metadata.
    """
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=chunk_size,
        chunk_overlap=chunk_overlap,
        separators=["\n\n", "\n", ". ", "? ", "! ", " ", ""],
    )

    chunks: list[dict[str, Any]] = []
    chunk_id = start_id

    for page in pages:
        page_text = (page.get("text") or "").strip()
        if not page_text:
            continue

        for chunk in splitter.split_text(page_text):
            cleaned_chunk = chunk.strip()
            if not cleaned_chunk:
                continue
            chunks.append(
                {
                    "chunk_id": chunk_id,
                    "file_name": page["file_name"],
                    "page": int(page["page"]),
                    "text": cleaned_chunk,
                }
            )
            chunk_id += 1

    return chunks
