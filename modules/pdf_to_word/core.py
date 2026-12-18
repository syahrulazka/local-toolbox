"""PDF -> Word (.docx) with pdf2docx (pure logic, no UI).

Text becomes editable paragraphs, with layout, tables and images kept where possible.
Scanned PDFs have no text layer, so their pages arrive in Word as images (no OCR).
"""
from __future__ import annotations

import io
from dataclasses import dataclass

from pdf2docx import Converter

from modules.common import safe_stem
from modules.pdf_common import MAX_FILE_SIZE, PdfToolError, open_pdf, page_count  # noqa: F401
from modules.pdf_to_image.core import PdfError, parse_page_range

WordError = PdfToolError
DOCX_MIME = 'application/vnd.openxmlformats-officedocument.wordprocessingml.document'


@dataclass
class Result:
    filename: str
    data: bytes
    pages: int
    has_text: bool   # False -> looks scanned; pages are images in Word


def convert(data: bytes, name: str, page_spec: str | None = None) -> Result:
    with open_pdf(data, name) as doc:
        try:
            pages = parse_page_range(page_spec, doc.page_count)
        except PdfError as exc:
            raise WordError(str(exc)) from exc
        has_text = any(doc[p].get_text().strip() for p in pages)
    out = io.BytesIO()
    try:
        cv = Converter(stream=data)
        try:
            cv.convert(out, pages=pages)
        finally:
            cv.close()
    except Exception as exc:  # noqa: BLE001 - pdf2docx raises many internal types
        raise WordError(f'{name}: this PDF could not be converted to Word.') from exc
    return Result(f'{safe_stem(name, "document")}.docx', out.getvalue(), len(pages), has_text)
