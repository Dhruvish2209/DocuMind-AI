"""
Key takeaways extractor with configurable depth and clean Markdown grouping.
"""

from __future__ import annotations

from utils.ai_service import generate_text, prepare_document_context


def generate_key_points(document_text: str, max_points: int = 12) -> str:
    """Extract grounded, non-redundant key takeaways sending document content once."""
    content = prepare_document_context(
        document_text,
        task_hint="preserve key insights, facts, numbers, definitions, risks, and action items",
    )

    prompt = (
        f"Extract the most important key takeaways from the document(s) below.\n\n"
        f"Requirements:\n"
        f"- Return up to {max_points} high-value takeaways.\n"
        f"- Group related insights under concise Markdown headings if helpful.\n"
        f"- Start each bullet with a **bold key phrase** followed by a crisp explanation.\n"
        f"- Include important numbers, dates, or definitions when present.\n"
        f"- Avoid repeating similar points and do not invent information.\n\n"
        f"Document(s):\n{content}"
    )

    return generate_text(
        prompt=prompt,
        system_instruction="You are an expert analyst specializing in distilling key insights from documents.",
        temperature=0.2,
    )
