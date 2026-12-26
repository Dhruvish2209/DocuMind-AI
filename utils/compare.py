"""
Multi-document comparison generator (similarities, differences, contradictions, matrix).
"""

from __future__ import annotations

from utils.ai_service import generate_text, prepare_document_context


def compare_documents(doc_texts: dict[str, str]) -> str:
    """
    Compare 2 or more documents side by side.
    Args:
        doc_texts: Mapping of {file_name: full_text}.
    """
    if len(doc_texts) < 2:
        raise ValueError("Select at least two documents to compare.")

    sections = []
    per_doc_limit_hint = "preserve scope, main arguments, methodology, metrics, dates, and conclusions for comparison"
    for name, text in doc_texts.items():
        condensed = prepare_document_context(text, task_hint=per_doc_limit_hint)
        sections.append(f"=== DOCUMENT: {name} ===\n{condensed}")

    combined = "\n\n".join(sections)

    prompt = (
        "Compare the following documents thoroughly and objectively.\n\n"
        "Structure your response with these Markdown sections:\n"
        "1. **High-Level Comparison Table** (dimensions such as Purpose, Scope, Key Findings, Tone/Approach, Dates/Metrics).\n"
        "2. **Shared Themes & Agreements**\n"
        "3. **Key Differences**\n"
        "4. **Contradictions or Gaps** (if any — explicitly state if none are found)\n"
        "5. **Synthesis / Recommendation**\n\n"
        "Rules:\n"
        "- Reference exact document names when attributing points.\n"
        "- Do not invent claims not present in the texts.\n\n"
        f"{combined}"
    )

    return generate_text(
        prompt=prompt,
        system_instruction="You are an expert research analyst comparing multiple source documents.",
        temperature=0.2,
    )
