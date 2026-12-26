"""
Executive summary generator supporting style and length controls with map-reduce fallback.
"""

from __future__ import annotations

from config import SUMMARY_LENGTH
from utils.ai_service import generate_text, prepare_document_context

STYLE_GUIDES = {
    "Executive": "Write a concise, polished executive summary with a short overview, core findings, and key implications.",
    "Detailed": "Write a comprehensive structured summary covering background, main sections, key evidence, and conclusions.",
    "Bullet Brief": "Write a crisp scannable brief using bold lead-in bullet points grouped under short headings.",
}


def generate_summary(
    document_text: str,
    style: str = "Executive",
    target_words: int = SUMMARY_LENGTH,
) -> str:
    """Generate a grounded summary sending document content exactly once."""
    content = prepare_document_context(
        document_text,
        task_hint="preserve major themes, arguments, findings, metrics, and conclusions for summarization",
    )
    guide = STYLE_GUIDES.get(style, STYLE_GUIDES["Executive"])

    prompt = (
        f"{guide}\n\n"
        f"Requirements:\n"
        f"- Target approximately {target_words} words (adjust moderately if needed for clarity).\n"
        f"- Stay strictly faithful to the document; do not invent information.\n"
        f"- If multiple documents are included, synthesize them clearly and note each document's contribution.\n"
        f"- Format cleanly in Markdown.\n\n"
        f"Document(s):\n{content}"
    )

    return generate_text(
        prompt=prompt,
        system_instruction="You are an expert executive analyst who writes accurate, grounded summaries.",
        temperature=0.2,
    )
