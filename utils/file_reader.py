"""
Multi-format document reader supporting PDF, DOCX, TXT, MD, and CSV.
Handles encoding detection, DOCX tables, and graceful OCR fallback for scanned PDFs.
"""

from __future__ import annotations

import csv
import io
from pathlib import Path
from typing import Any

import fitz  # PyMuPDF
from charset_normalizer import from_bytes
from docx import Document

from config import MIN_PAGE_TEXT_CHARS

try:
    import pytesseract
    from PIL import Image

    _HAS_OCR = True
except Exception:
    _HAS_OCR = False


def _decode_bytes(raw: bytes) -> str:
    """Decode arbitrary text bytes with charset detection and clean fallbacks."""
    if not raw:
        return ""
    try:
        return raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        pass
    # Prefer charset_normalizer on substantial content; on tiny samples fall back to cp1252/latin-1
    if len(raw) >= 64:
        match = from_bytes(raw).best()
        if match is not None:
            return str(match)
    try:
        return raw.decode("cp1252")
    except UnicodeDecodeError:
        return raw.decode("latin-1", errors="replace")


def _ocr_pdf_page(page: fitz.Page) -> str:
    """Attempt OCR on a scanned PDF page if pytesseract + Pillow are available."""
    if not _HAS_OCR:
        return ""
    try:
        pix = page.get_pixmap(dpi=200)
        img = Image.open(io.BytesIO(pix.tobytes("png")))
        return pytesseract.image_to_string(img) or ""
    except Exception:
        return ""


def _iter_docx_blocks(document: Document):
    """Yield paragraphs and tables from a DOCX document in approximate body order."""
    from docx.oxml.table import CT_Tbl
    from docx.oxml.text.paragraph import CT_P
    from docx.table import Table
    from docx.text.paragraph import Paragraph

    body = document.element.body
    for child in body.iterchildren():
        if isinstance(child, CT_P):
            text = Paragraph(child, document).text.strip()
            if text:
                yield text
        elif isinstance(child, CT_Tbl):
            table = Table(child, document)
            rows_text = []
            for row in table.rows:
                cells = [cell.text.strip().replace("\n", " ") for cell in row.cells]
                if any(cells):
                    rows_text.append(" | ".join(cells))
            if rows_text:
                yield "\n".join(rows_text)


def extract_text(uploaded_file: Any) -> tuple[list[dict[str, Any]], list[str]]:
    """
    Extract text from an uploaded file while preserving page metadata.

    Returns:
        (pages, warnings)
        where each page is {"file_name": str, "page": int, "text": str}.
    """
    file_name = uploaded_file.name
    ext = Path(file_name).suffix.lower().lstrip(".")
    warnings: list[str] = []

    if hasattr(uploaded_file, "seek"):
        uploaded_file.seek(0)
    raw_bytes = uploaded_file.read()
    if hasattr(uploaded_file, "seek"):
        uploaded_file.seek(0)

    if not raw_bytes:
        return [], [f"'{file_name}' is empty."]

    # PDF
    if ext == "pdf":
        pages: list[dict[str, Any]] = []
        scanned_pages: list[int] = []
        ocr_used = 0

        pdf = fitz.open(stream=raw_bytes, filetype="pdf")
        try:
            for page_number, page in enumerate(pdf, start=1):
                text = (page.get_text("text") or "").strip()

                if len(text) < MIN_PAGE_TEXT_CHARS:
                    ocr_text = _ocr_pdf_page(page).strip()
                    if len(ocr_text) >= MIN_PAGE_TEXT_CHARS:
                        text = ocr_text
                        ocr_used += 1
                    else:
                        scanned_pages.append(page_number)

                if text:
                    pages.append(
                        {
                            "file_name": file_name,
                            "page": page_number,
                            "text": text,
                        }
                    )
        finally:
            pdf.close()

        if ocr_used:
            warnings.append(f"'{file_name}': Read text from {ocr_used} scanned page(s).")
        if scanned_pages:
            sample = ", ".join(str(p) for p in scanned_pages[:5])
            suffix = "..." if len(scanned_pages) > 5 else ""
            warnings.append(
                f"'{file_name}': {len(scanned_pages)} page(s) (pages {sample}{suffix}) appear to be scanned images and couldn't be read."
            )
        return pages, warnings

    # DOCX (paragraphs + tables)
    if ext == "docx":
        document = Document(io.BytesIO(raw_bytes))
        blocks = list(_iter_docx_blocks(document))
        text = "\n\n".join(blocks).strip()
        if not text:
            warnings.append(f"'{file_name}' contains no readable text.")
            return [], warnings
        return [{"file_name": file_name, "page": 1, "text": text}], warnings

    # TXT / MD
    if ext in {"txt", "md"}:
        text = _decode_bytes(raw_bytes).strip()
        if not text:
            warnings.append(f"'{file_name}' contains no readable text.")
            return [], warnings
        return [{"file_name": file_name, "page": 1, "text": text}], warnings

    # CSV (convert rows into readable header-preserved blocks)
    if ext == "csv":
        decoded = _decode_bytes(raw_bytes)
        reader = csv.reader(io.StringIO(decoded))
        rows = [row for row in reader if any(cell.strip() for cell in row)]
        if not rows:
            warnings.append(f"'{file_name}' contains no readable rows.")
            return [], warnings

        header = rows[0]
        data_rows = rows[1:]
        if not data_rows:
            return [{"file_name": file_name, "page": 1, "text": " | ".join(header)}], warnings

        rows_per_page = 40
        pages = []
        for idx in range(0, len(data_rows), rows_per_page):
            batch = data_rows[idx : idx + rows_per_page]
            lines = ["Columns: " + " | ".join(header)]
            for r_offset, row in enumerate(batch, start=idx + 1):
                pairs = [
                    f"{header[c] if c < len(header) else f'col_{c+1}'}: {val.strip()}"
                    for c, val in enumerate(row)
                ]
                lines.append(f"Row {r_offset}: " + "; ".join(pairs))
            pages.append(
                {
                    "file_name": file_name,
                    "page": (idx // rows_per_page) + 1,
                    "text": "\n".join(lines),
                }
            )
        return pages, warnings

    raise ValueError(f"Unsupported file format: .{ext}")
