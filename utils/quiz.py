"""
Structured MCQ quiz generator with difficulty control, correct_index, and explanations.
"""

from __future__ import annotations

from pydantic import BaseModel, Field

from config import DEFAULT_QUIZ_COUNT
from utils.ai_service import generate_structured, prepare_document_context


class QuizQuestion(BaseModel):
    question: str = Field(description="Clear multiple-choice question grounded in the text.")
    options: list[str] = Field(description="Exactly 4 distinct answer choices.", min_length=4, max_length=4)
    correct_index: int = Field(description="0-based index (0, 1, 2, or 3) of the single correct option.", ge=0, le=3)
    explanation: str = Field(description="Brief 1-2 sentence explanation citing why the answer is correct.")


class QuizSet(BaseModel):
    questions: list[QuizQuestion]


def generate_quiz(
    document_text: str,
    count: int = DEFAULT_QUIZ_COUNT,
    difficulty: str = "Medium",
) -> list[dict]:
    """Generate structured MCQ quiz questions sending document content once."""
    content = prepare_document_context(
        document_text,
        task_hint="preserve factual claims, cause-effect relationships, comparisons, and technical details",
    )

    difficulty_guide = {
        "Easy": "Focus on foundational definitions, explicit facts, and core terminology.",
        "Medium": "Mix factual recall with conceptual understanding and application.",
        "Hard": "Focus on nuanced distinctions, edge cases, multi-step reasoning, and synthesis.",
    }.get(difficulty, "Mix factual recall with conceptual understanding.")

    prompt = (
        f"Generate exactly {count} multiple-choice quiz questions strictly from the document(s) below.\n\n"
        f"Difficulty: {difficulty} — {difficulty_guide}\n\n"
        f"Requirements:\n"
        f"- Exactly 4 plausible, distinct options per question (no 'All of the above' unless necessary).\n"
        f"- Set `correct_index` (0-3) accurately to the right option.\n"
        f"- Vary the position of the correct answer across questions.\n"
        f"- Include a clear `explanation` grounded in the text.\n"
        f"- Do not invent information outside the document.\n\n"
        f"Document(s):\n{content}"
    )

    result = generate_structured(
        prompt=prompt,
        schema_model=QuizSet,
        system_instruction="You are an expert assessment designer creating accurate, unambiguous quizzes.",
        temperature=0.3,
    )

    questions: list[dict] = []
    for q in result.questions:
        idx = q.correct_index if 0 <= q.correct_index < len(q.options) else 0
        questions.append(
            {
                "question": q.question,
                "options": q.options,
                "correct_index": idx,
                "answer": q.options[idx],
                "explanation": q.explanation,
            }
        )
    return questions
