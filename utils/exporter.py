"""
Export utilities for Markdown, Anki-compatible CSV, and PDF (via PyMuPDF Story).
Requires zero extra third-party packages beyond PyMuPDF.
"""

from __future__ import annotations

import csv
import html
import io
import re
from typing import Any

import fitz  # PyMuPDF


def _markdown_to_simple_html(title: str, markdown_text: str) -> str:
    """Convert common Markdown elements into clean HTML for PyMuPDF Story PDF export."""
    lines = markdown_text.replace("\r\n", "\n").split("\n")
    parts: list[str] = [
        f"<h1>{html.escape(title)}</h1>",
    ]
    in_list = False

    def close_list():
        nonlocal in_list
        if in_list:
            parts.append("</ul>")
            in_list = False

    def inline_fmt(text: str) -> str:
        escaped = html.escape(text)
        escaped = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", escaped)
        escaped = re.sub(r"\*(.+?)\*", r"<i>\1</i>", escaped)
        escaped = re.sub(r"`(.+?)`", r"<code>\1</code>", escaped)
        return escaped

    for raw in lines:
        line = raw.strip()
        if not line:
            close_list()
            continue

        if line.startswith("### "):
            close_list()
            parts.append(f"<h3>{inline_fmt(line[4:])}</h3>")
        elif line.startswith("## "):
            close_list()
            parts.append(f"<h2>{inline_fmt(line[3:])}</h2>")
        elif line.startswith("# "):
            close_list()
            parts.append(f"<h2>{inline_fmt(line[2:])}</h2>")
        elif re.match(r"^[-*•]\s+", line):
            if not in_list:
                parts.append("<ul>")
                in_list = True
            parts.append(f"<li>{inline_fmt(re.sub(r'^[-*•]\s+', '', line))}</li>")
        elif re.match(r"^\d+\.\s+", line):
            close_list()
            parts.append(f"<p>{inline_fmt(line)}</p>")
        elif line in {"---", "***"}:
            close_list()
            parts.append("<hr/>")
        else:
            close_list()
            parts.append(f"<p>{inline_fmt(line)}</p>")

    close_list()

    css = """
    body { font-family: sans-serif; font-size: 10.5pt; color: #1f2937; line-height: 1.5; }
    h1 { font-size: 20pt; color: #1d4ed8; border-bottom: 1.5px solid #dbeafe; padding-bottom: 6px; }
    h2 { font-size: 14pt; color: #1e3a8a; margin-top: 14px; }
    h3 { font-size: 11.5pt; color: #334155; margin-top: 10px; }
    p, li { margin-bottom: 6px; }
    ul { margin-top: 4px; margin-bottom: 8px; }
    code { font-family: monospace; background: #f1f5f9; padding: 1px 4px; }
    hr { border: none; border-top: 1px solid #cbd5e1; margin: 12px 0; }
    """
    return f"<html><head><style>{css}</style></head><body>{''.join(parts)}</body></html>"


def to_pdf_bytes(title: str, markdown_text: str) -> bytes:
    """Render Markdown content into a styled PDF byte buffer using PyMuPDF Story."""
    html_content = _markdown_to_simple_html(title, markdown_text)
    story = fitz.Story(html=html_content)
    buffer = io.BytesIO()
    writer = fitz.DocumentWriter(buffer)

    mediabox = fitz.paper_rect("a4")
    where = mediabox + (42, 42, -42, -42)

    more = True
    while more:
        device = writer.begin_page(mediabox)
        more, _ = story.place(where)
        story.draw(device)
        writer.end_page()

    writer.close()
    return buffer.getvalue()


def flashcards_to_csv(flashcards: list[dict[str, Any]]) -> str:
    """Export flashcards as Anki-friendly CSV (Question, Answer, Category)."""
    out = io.StringIO()
    writer = csv.writer(out)
    writer.writerow(["Question", "Answer", "Category"])
    for card in flashcards:
        writer.writerow(
            [
                card.get("question", ""),
                card.get("answer", ""),
                card.get("category", "General"),
            ]
        )
    return out.getvalue()


def flashcards_to_markdown(flashcards: list[dict[str, Any]], title: str = "Flashcards") -> str:
    lines = [f"# {title}", ""]
    for i, card in enumerate(flashcards, start=1):
        category = card.get("category", "")
        tag = f" *({category})*" if category else ""
        lines.append(f"### Card {i}{tag}")
        lines.append(f"**Q:** {card.get('question', '')}")
        lines.append(f"**A:** {card.get('answer', '')}")
        lines.append("")
    return "\n".join(lines)


def quiz_to_markdown(quiz: list[dict[str, Any]], title: str = "Quiz") -> str:
    lines = [f"# {title}", ""]
    for i, q in enumerate(quiz, start=1):
        lines.append(f"### {i}. {q.get('question', '')}")
        options = q.get("options", [])
        for opt_idx, opt in enumerate(options):
            letter = chr(ord("A") + opt_idx)
            lines.append(f"- {letter}. {opt}")
        correct_idx = q.get("correct_index")
        answer = q.get("answer", "")
        if isinstance(correct_idx, int) and 0 <= correct_idx < len(options):
            answer = f"{chr(ord('A') + correct_idx)}. {options[correct_idx]}"
        lines.append(f"\n**Answer:** {answer}")
        if q.get("explanation"):
            lines.append(f"**Explanation:** {q['explanation']}")
        lines.append("")
    return "\n".join(lines)


def chat_to_markdown(messages: list[dict[str, Any]], title: str = "Chat Transcript") -> str:
    lines = [f"# {title}", ""]
    for msg in messages:
        role = "User" if msg.get("role") == "user" else "DocuMind AI"
        lines.append(f"## {role}")
        lines.append(msg.get("content", ""))
        sources = msg.get("sources") or []
        if sources:
            src_str = ", ".join(f"{s['file_name']} (p.{s['page']})" for s in sources)
            lines.append(f"\n*Sources: {src_str}*")
        lines.append("")
    return "\n".join(lines)
