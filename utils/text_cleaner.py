"""
Text cleaning utilities preserving file and page metadata.
"""

from __future__ import annotations

import re
from typing import Any


def clean_text(pages: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """
    Clean extracted document pages while preserving metadata and dropping blank pages.
    """
    cleaned_pages: list[dict[str, Any]] = []

    for page in pages:
        text = page.get("text") or ""

        # Remove null bytes and non-printable control characters (keep \n and \t)
        text = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]", "", text)

        # Normalize Windows/Mac line endings
        text = text.replace("\r\n", "\n").replace("\r", "\n")

        # Re-join words hyphenated across line breaks (e.g., "informa-\ntion")
        text = re.sub(r"([A-Za-z])-\n([a-z])", r"\1\2", text)

        # Collapse repeated spaces and tabs
        text = re.sub(r"[ \t]+", " ", text)

        # Collapse excessive blank lines
        text = re.sub(r"\n\s*\n+", "\n\n", text)

        text = text.strip()
        if not text:
            continue

        cleaned_pages.append(
            {
                "file_name": page["file_name"],
                "page": int(page["page"]),
                "text": text,
            }
        )

    return cleaned_pages
