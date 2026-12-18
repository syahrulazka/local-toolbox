"""Split a PDF: extract selected pages into one PDF, or every selected page into its own PDF."""
from __future__ import annotations

import io
import zipfile

import pymupdf as fitz

from modules.common import safe_stem
from modules.pdf_common import MAX_FILE_SIZE, PdfToolError, open_pdf, page_count, save  # noqa: F401
from modules.pdf_to_image.core import PdfError, parse_page_range

SplitError = PdfToolError
MODES = ('extract', 'each')


def split(data: bytes, name: str, page_spec: str | None = None, mode: str = 'extract'):
    """Return (filename, bytes, mime). 'extract' -> one PDF; 'each' -> ZIP of one-page PDFs."""
    if mode not in MODES:
        raise SplitError('Unknown split mode.')
    stem = safe_stem(name, 'document')
    with open_pdf(data, name) as doc:
        try:
            pages = parse_page_range(page_spec, doc.page_count)
        except PdfError as exc:
            raise SplitError(str(exc)) from exc
        if mode == 'extract':
            with fitz.open() as out:
                for p in pages:
                    out.insert_pdf(doc, from_page=p, to_page=p)
                return f'{stem}_pages.pdf', save(out), 'application/pdf'
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, 'w', zipfile.ZIP_DEFLATED) as zf:
            for p in pages:
                with fitz.open() as out:
                    out.insert_pdf(doc, from_page=p, to_page=p)
                    zf.writestr(f'{stem}_page{p + 1:03d}.pdf', save(out))
        return f'{stem}_split.zip', buf.getvalue(), 'application/zip'
