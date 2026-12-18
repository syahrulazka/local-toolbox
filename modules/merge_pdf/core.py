"""Merge several PDFs into one, in the given order (pure logic, no UI)."""
from __future__ import annotations

import pymupdf as fitz

from modules.pdf_common import MAX_FILE_SIZE, PdfToolError, open_pdf, page_count, save  # noqa: F401

MergeError = PdfToolError


def merge(files: list[tuple[str, bytes]]) -> bytes:
    """Return one PDF containing every page of every file, in order."""
    if len(files) < 2:
        raise MergeError('Add at least two PDF files.')
    with fitz.open() as out:
        for name, data in files:
            with open_pdf(data, name) as doc:
                out.insert_pdf(doc)
        return save(out)
