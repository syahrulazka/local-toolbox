"""Opening and validating PDFs, shared by the PDF tools."""
from __future__ import annotations

import pymupdf as fitz

from modules.common import MB

MAX_FILE_SIZE = 200 * MB


class PdfToolError(Exception):
    """User-facing error (message in English)."""


def open_pdf(data: bytes, name: str) -> fitz.Document:
    if len(data) > MAX_FILE_SIZE:
        raise PdfToolError(f'{name}: file is larger than 200 MB.')
    try:
        doc = fitz.open(stream=data, filetype='pdf')
    except Exception as exc:  # noqa: BLE001
        raise PdfToolError(f'{name}: not a valid PDF, or the file is damaged.') from exc
    if doc.needs_pass:
        doc.close()
        raise PdfToolError(f'{name}: this PDF is password-protected. Unlock it first.')
    if doc.page_count < 1:
        doc.close()
        raise PdfToolError(f'{name}: this PDF has no pages.')
    return doc


def page_count(data: bytes, name: str = 'file.pdf') -> int:
    with open_pdf(data, name) as doc:
        return doc.page_count


def save(doc: fitz.Document) -> bytes:
    return doc.tobytes(garbage=3, deflate=True)
