"""PDF -> image conversion (pure logic, no UI)."""
from __future__ import annotations

import io
import re
import zipfile
from dataclasses import dataclass

import pymupdf as fitz

from modules.common import MB, safe_stem

MAX_SIZE = 200 * MB
ALLOWED_DPI = (72, 150, 300)
FORMATS = ('png', 'jpg')


class PdfError(Exception):
    """User-facing error (message in English)."""


class PasswordRequired(PdfError):
    pass


class WrongPassword(PdfError):
    pass


def parse_page_range(spec: str | None, page_count: int) -> list[int]:
    """Parse '1-3, 5', '4-', '-2' into sorted unique 0-based page indices.

    Empty spec means all pages. Raises PdfError on invalid input.
    """
    if page_count < 1:
        raise PdfError('This PDF has no pages.')
    if spec is None or not spec.strip():
        return list(range(page_count))
    pages: set[int] = set()
    for part in spec.split(','):
        part = part.strip()
        if not part:
            continue
        m = re.fullmatch(r'(\d*)\s*-\s*(\d*)', part)
        if m:
            a, b = m.groups()
            if not a and not b:
                raise PdfError(f'Invalid page range: "{part}"')
            start = int(a) if a else 1
            end = int(b) if b else page_count
        elif part.isdigit():
            start = end = int(part)
        else:
            raise PdfError(f'Invalid page range: "{part}"')
        if start < 1 or end < 1:
            raise PdfError('Page numbers start at 1.')
        if start > end:
            raise PdfError(f'Range is reversed: "{part}"')
        if start > page_count:
            raise PdfError(f'Page {start} is past the last page ({page_count}).')
        pages.update(range(start - 1, min(end, page_count)))
    if not pages:
        raise PdfError('No pages selected.')
    return sorted(pages)


def open_pdf(data: bytes, password: str | None = None) -> fitz.Document:
    if len(data) > MAX_SIZE:
        raise PdfError('File is larger than the 200 MB limit.')
    try:
        doc = fitz.open(stream=data, filetype='pdf')
    except Exception as exc:  # noqa: BLE001
        raise PdfError('This is not a valid PDF, or the file is damaged.') from exc
    if doc.needs_pass:
        if not password:
            doc.close()
            raise PasswordRequired('This PDF is locked. Enter its password.')
        if not doc.authenticate(password):
            doc.close()
            raise WrongPassword('Wrong password.')
    if doc.page_count < 1:
        doc.close()
        raise PdfError('This PDF has no pages.')
    return doc


def needs_password(data: bytes) -> bool:
    try:
        with fitz.open(stream=data, filetype='pdf') as doc:
            return bool(doc.needs_pass)
    except Exception:  # noqa: BLE001
        return False


def page_count(data: bytes, password: str | None = None) -> int:
    with open_pdf(data, password) as doc:
        return doc.page_count


def thumbnails(data: bytes, password: str | None = None, limit: int = 12,
               width: int = 160) -> list[tuple[int, bytes]]:
    """PNG thumbnails (1-based page number, bytes) of the first `limit` pages."""
    out = []
    with open_pdf(data, password) as doc:
        for i in range(min(limit, doc.page_count)):
            page = doc[i]
            zoom = width / max(page.rect.width, 1)
            pix = page.get_pixmap(matrix=fitz.Matrix(zoom, zoom), alpha=False)
            out.append((i + 1, pix.tobytes('png')))
    return out


@dataclass
class Result:
    filename: str
    data: bytes
    mime: str
    count: int


def render_page(page: fitz.Page, fmt: str, dpi: int, quality: int) -> bytes:
    pix = page.get_pixmap(dpi=dpi, alpha=False)
    if fmt == 'png':
        return pix.tobytes('png')
    return pix.tobytes('jpg', jpg_quality=quality)


def convert(data: bytes, source_name: str, fmt: str = 'png', dpi: int = 150,
            quality: int = 90, page_spec: str | None = None,
            password: str | None = None) -> Result:
    fmt = fmt.lower()
    if fmt == 'jpeg':
        fmt = 'jpg'
    if fmt not in FORMATS:
        raise PdfError('Format must be PNG or JPG.')
    if dpi not in ALLOWED_DPI:
        raise PdfError('DPI must be 72, 150 or 300.')
    if not 50 <= quality <= 100:
        raise PdfError('JPG quality must be between 50 and 100.')
    stem = safe_stem(source_name, 'document')
    mime = 'image/png' if fmt == 'png' else 'image/jpeg'
    with open_pdf(data, password) as doc:
        indices = parse_page_range(page_spec, doc.page_count)
        names = [f'{stem}_page{i + 1:03d}.{fmt}' for i in indices]
        if len(indices) == 1:
            img = render_page(doc[indices[0]], fmt, dpi, quality)
            return Result(names[0], img, mime, 1)
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, 'w', zipfile.ZIP_STORED) as zf:
            for i, name in zip(indices, names):
                zf.writestr(name, render_page(doc[i], fmt, dpi, quality))
        return Result(f'{stem}_images.zip', buf.getvalue(), 'application/zip', len(indices))
