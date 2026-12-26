"""
Structured flashcard generator using Pydantic schema enforcement.
"""

from __future__ import annotations

from pydantic import BaseModel, Field

from config import DEFAULT_FLASHCARD_COUNT
from utils.ai_service import generate_structured, prepare_document_context


class Flashcard(BaseModel):
    question: str = Field(description="Clear, concise study question testing one concept.")
    answer: str = Field(description="Accurate, brief answer grounded in the document.")
    category: str = Field(default="Core Concept", description="Short 1-3 word topic tag.")


class FlashcardDeck(BaseModel):
    cards: list[Flashcard]


def generate_flashcards(
    document_text: str,
    count: int = DEFAULT_FLASHCARD_COUNT,
) -> list[dict[str, str]]:
    """Generate structured study flashcards sending document content once."""
    content = prepare_document_context(
        document_text,
        task_hint="preserve testable concepts, definitions, processes, formulas, and key facts",
    )

    prompt = (
        f"Create {count} high-quality study flashcards strictly grounded in the document(s) below.\n\n"
        f"Guidelines:\n"
        f"- Generate exactly {count} distinct flashcards covering the most important concepts.\n"
        f"- Keep questions unambiguous and answers concise (1-3 sentences).\n"
        f"- Assign a short topic tag to `category` (e.g., Definition, Architecture, Metric, Process).\n"
        f"- Do not invent facts outside the text.\n\n"
        f"Document(s):\n{content}"
    )

    result = generate_structured(
        prompt=prompt,
        schema_model=FlashcardDeck,
        system_instruction="You are an expert educator building accurate spaced-repetition flashcards.",
        temperature=0.25,
    )
    return [card.model_dump() for card in result.cards]
