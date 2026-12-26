"""
Centralized Google Gemini AI service with:
- Lazy client initialization with explicit HTTP timeout (never hangs forever)
- Automatic model fallback across healthy Flash models on 404/429/503/504/timeout
- Streaming responses for chat with safe chunk extraction
- Structured JSON outputs via Pydantic response_schema + safe fallback
- Map-reduce helper for very large documents
- Query rewriting for multi-turn follow-up questions
"""

from __future__ import annotations

import json
import logging
import os
import re
from typing import Iterator, Type, TypeVar

from dotenv import load_dotenv
from google import genai
from google.genai import types
from pydantic import BaseModel

from config import (
    DEFAULT_TEMPERATURE,
    FALLBACK_MODELS,
    MAP_CHUNK_CHARS,
    MAX_SINGLE_PASS_CHARS,
    MODEL_NAME,
    REQUEST_TIMEOUT_MS,
)

load_dotenv()

logger = logging.getLogger(__name__)
T = TypeVar("T", bound=BaseModel)


class AIServiceError(RuntimeError):
    """User-friendly error raised for configuration or AI service failures."""


def _read_api_key() -> str:
    """Read Gemini API key from environment, .env, or Streamlit Cloud secrets."""
    load_dotenv(override=False)
    key = os.getenv("GOOGLE_API_KEY", "").strip() or os.getenv("GEMINI_API_KEY", "").strip()
    if key:
        return key
    try:
        import streamlit as st

        for name in ("GOOGLE_API_KEY", "GEMINI_API_KEY"):
            val = st.secrets.get(name, "")
            if isinstance(val, str) and val.strip():
                return val.strip()
    except Exception:
        pass
    return ""


def _get_client(timeout_ms: int = REQUEST_TIMEOUT_MS) -> genai.Client:
    api_key = _read_api_key()
    if not api_key:
        logger.error("API key is not configured in environment or Streamlit secrets.")
        raise AIServiceError(
            "The AI assistant is temporarily unavailable. Please try again later."
        )
    return genai.Client(
        api_key=api_key,
        http_options=types.HttpOptions(timeout=timeout_ms),
    )


def _candidate_models(primary_model: str = MODEL_NAME) -> list[str]:
    ordered = [primary_model]
    for m in FALLBACK_MODELS:
        if m not in ordered:
            ordered.append(m)
    return ordered


def _strip_code_fences(text: str) -> str:
    cleaned = text.strip()
    match = re.match(r"^```(?:json)?\s*(.*?)\s*```$", cleaned, flags=re.DOTALL | re.IGNORECASE)
    if match:
        return match.group(1).strip()
    return cleaned


def _extract_chunk_text(chunk) -> str:
    text = getattr(chunk, "text", None)
    if text:
        return text
    # Defensive fallback if response stores text in candidates[0].content.parts
    candidates = getattr(chunk, "candidates", None) or []
    parts_out: list[str] = []
    for cand in candidates:
        content = getattr(cand, "content", None)
        for part in (getattr(content, "parts", None) or []):
            ptext = getattr(part, "text", None)
            if ptext:
                parts_out.append(ptext)
    return "".join(parts_out)


def _is_fallback_worthy(exc: Exception) -> bool:
    if isinstance(exc, AIServiceError):
        return False
    msg = str(exc).lower()
    return any(
        tok in msg
        for tok in (
            "404",
            "not_found",
            "429",
            "resource_exhausted",
            "quota",
            "rate",
            "500",
            "503",
            "504",
            "unavailable",
            "deadline",
            "timeout",
            "timed out",
        )
    )


def _friendly_error(exc: Exception) -> AIServiceError:
    logger.exception("AI service call failed: %s", exc)
    msg = str(exc)
    lower = msg.lower()
    if "api_key" in lower or "permission" in lower or "unauthenticated" in lower:
        return AIServiceError("The AI assistant is temporarily unavailable. Please try again later.")
    if "429" in msg or "quota" in lower or "rate" in lower or "resource_exhausted" in lower:
        return AIServiceError("Our AI assistant is busy right now. Please wait a moment and try again.")
    if "timeout" in lower or "timed out" in lower or "deadline" in lower or "unavailable" in lower or "503" in msg or "504" in msg:
        return AIServiceError("The response took longer than expected. Please try again in a few seconds.")
    return AIServiceError("Something went wrong while generating your response. Please try again.")


def generate_text(
    prompt: str,
    system_instruction: str | None = None,
    temperature: float = DEFAULT_TEMPERATURE,
    model: str = MODEL_NAME,
    timeout_ms: int = REQUEST_TIMEOUT_MS,
) -> str:
    """Single-call text generation with automatic model fallback and timeout."""
    cfg = types.GenerateContentConfig(
        system_instruction=system_instruction,
        temperature=temperature,
    )
    client = _get_client(timeout_ms=timeout_ms)
    last_exc: Exception | None = None

    for candidate in _candidate_models(model):
        try:
            response = client.models.generate_content(
                model=candidate,
                contents=prompt,
                config=cfg,
            )
            text = _extract_chunk_text(response).strip()
            if text:
                return text
        except Exception as exc:
            last_exc = exc
            if _is_fallback_worthy(exc):
                continue
            raise _friendly_error(exc) from exc

    if last_exc is not None:
        raise _friendly_error(last_exc) from last_exc
    raise AIServiceError("We couldn't generate a response right now. Please try again.")


def generate_stream(
    prompt: str,
    system_instruction: str | None = None,
    temperature: float = DEFAULT_TEMPERATURE,
    model: str = MODEL_NAME,
    timeout_ms: int = REQUEST_TIMEOUT_MS,
) -> Iterator[str]:
    """
    Stream text deltas from Gemini with automatic model fallback.
    Only falls back to the next model if no text has been emitted yet.
    """
    cfg = types.GenerateContentConfig(
        system_instruction=system_instruction,
        temperature=temperature,
    )
    client = _get_client(timeout_ms=timeout_ms)
    last_exc: Exception | None = None

    for candidate in _candidate_models(model):
        emitted_any = False
        try:
            stream = client.models.generate_content_stream(
                model=candidate,
                contents=prompt,
                config=cfg,
            )
            for chunk in stream:
                text = _extract_chunk_text(chunk)
                if text:
                    emitted_any = True
                    yield text
            if emitted_any:
                return
        except Exception as exc:
            last_exc = exc
            if not emitted_any and _is_fallback_worthy(exc):
                continue
            raise _friendly_error(exc) from exc

    if last_exc is not None:
        raise _friendly_error(last_exc) from last_exc
    raise AIServiceError("We couldn't generate a response right now. Please try again.")


def generate_structured(
    prompt: str,
    schema_model: Type[T],
    system_instruction: str | None = None,
    temperature: float = 0.2,
    model: str = MODEL_NAME,
    timeout_ms: int = REQUEST_TIMEOUT_MS,
) -> T:
    """
    Generate strongly-typed Pydantic output using Gemini structured JSON output.
    Falls back across healthy models and parses fenced JSON safely if needed.
    """
    cfg = types.GenerateContentConfig(
        system_instruction=system_instruction,
        temperature=temperature,
        response_mime_type="application/json",
        response_schema=schema_model,
    )
    client = _get_client(timeout_ms=timeout_ms)
    last_exc: Exception | None = None

    for candidate in _candidate_models(model):
        try:
            response = client.models.generate_content(
                model=candidate,
                contents=prompt,
                config=cfg,
            )
            parsed = getattr(response, "parsed", None)
            if parsed is not None:
                if isinstance(parsed, schema_model):
                    return parsed
                return schema_model.model_validate(parsed)

            raw_text = _strip_code_fences(_extract_chunk_text(response))
            return schema_model.model_validate(json.loads(raw_text))
        except Exception as exc:
            last_exc = exc
            if _is_fallback_worthy(exc):
                continue
            raise _friendly_error(exc) from exc

    if last_exc is not None:
        raise _friendly_error(last_exc) from last_exc
    raise AIServiceError("We couldn't generate that content right now. Please try again.")


def prepare_document_context(
    document_text: str,
    task_hint: str = "preserve all key facts, concepts, figures, definitions, and conclusions",
) -> str:
    """
    Return document_text directly if within MAX_SINGLE_PASS_CHARS.
    For very large documents, run a fast map-step distillation so downstream
    tools stay accurate without hitting context limits.
    """
    if len(document_text) <= MAX_SINGLE_PASS_CHARS:
        return document_text

    segments = [
        document_text[i : i + MAP_CHUNK_CHARS]
        for i in range(0, len(document_text), MAP_CHUNK_CHARS)
    ]
    distilled_parts: list[str] = []
    for idx, seg in enumerate(segments, start=1):
        part = generate_text(
            prompt=(
                f"Distill segment {idx}/{len(segments)} of a large document collection. "
                f"Goal: {task_hint}. Keep important details, names, metrics, and structure.\n\n"
                f"Segment:\n{seg}"
            ),
            system_instruction="You are a precise document analyst. Preserve facts without inventing details.",
            temperature=0.1,
        )
        distilled_parts.append(f"### Segment {idx}\n{part}")
    return "\n\n".join(distilled_parts)


RAG_SYSTEM_INSTRUCTION = """You are DocuMind AI, an accurate document intelligence assistant.

Rules:
1. Answer ONLY using the provided Retrieved Context.
2. Use Conversation History solely to resolve follow-up references (pronouns, ellipses), never as factual truth.
3. Cite sources inline using bracketed tags like [file.pdf, p.3] matching the provided source headers.
4. If the answer is not supported by the Retrieved Context, clearly say: "I couldn't find that information in the uploaded document(s)."
5. Be concise, well-structured, and never fabricate facts."""


def _build_rag_prompt(context: str, question: str, chat_history: str = "") -> str:
    history_block = f"Conversation History:\n{chat_history}\n\n" if chat_history.strip() else ""
    return (
        f"{history_block}"
        f"Retrieved Context:\n{context}\n\n"
        f"Current Question:\n{question}"
    )


def ask_gemini(context: str, question: str, chat_history: str = "") -> str:
    """Grounded RAG answer (non-streaming)."""
    return generate_text(
        prompt=_build_rag_prompt(context, question, chat_history),
        system_instruction=RAG_SYSTEM_INSTRUCTION,
        temperature=0.15,
    )


def ask_gemini_stream(context: str, question: str, chat_history: str = "") -> Iterator[str]:
    """Grounded RAG answer (streaming)."""
    return generate_stream(
        prompt=_build_rag_prompt(context, question, chat_history),
        system_instruction=RAG_SYSTEM_INSTRUCTION,
        temperature=0.15,
    )


def rewrite_query(question: str, chat_history: str) -> str:
    """Rewrite a follow-up question into a standalone search query using recent history."""
    if not chat_history.strip():
        return question
    try:
        rewritten = generate_text(
            prompt=(
                "Rewrite the user's latest question into a standalone search query "
                "using the conversation history for context. Return ONLY the rewritten query, "
                "with no quotes or explanation. If it is already standalone, return it unchanged.\n\n"
                f"Conversation History:\n{chat_history}\n\n"
                f"Latest Question:\n{question}"
            ),
            temperature=0.0,
            timeout_ms=8_000,
        )
        return rewritten or question
    except Exception:
        return question
