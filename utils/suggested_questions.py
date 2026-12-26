"""
Structured suggested questions generator using Pydantic schema enforcement.
"""

from __future__ import annotations

from pydantic import BaseModel, Field

from config import DEFAULT_SUGGESTED_QUESTIONS
from utils.ai_service import generate_structured, prepare_document_context


class SuggestedQuestions(BaseModel):
    questions: list[str] = Field(description="Thoughtful, answerable questions grounded in the document.")


def generate_suggested_questions(
    document_text: str,
    count: int = DEFAULT_SUGGESTED_QUESTIONS,
) -> list[str]:
    """Generate clickable follow-up questions sending document content once."""
    content = prepare_document_context(
        document_text,
        task_hint="preserve major topics, concepts, claims, and open questions",
    )

    prompt = (
        f"Generate {count} insightful, specific questions that a user can ask to deeply understand the document(s) below.\n\n"
        f"Requirements:\n"
        f"- Every question MUST be directly answerable from the document(s).\n"
        f"- Mix overview, analytical, and detail-oriented questions.\n"
        f"- Keep each question concise (one sentence).\n"
        f"- Do not include answers or numbering prefixes.\n\n"
        f"Document(s):\n{content}"
    )

    result = generate_structured(
        prompt=prompt,
        schema_model=SuggestedQuestions,
        system_instruction="You are an expert tutor helping users explore complex documents.",
        temperature=0.3,
    )
    return [q.strip() for q in result.questions if q.strip()]
