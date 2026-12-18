"""Rotate pages of a PDF (pure logic, no UI)."""
from __future__ import annotations

from modules.common import safe_stem
from modules.pdf_common import MAX_FILE_SIZE, PdfToolError, open_pdf, page_count, save  # noqa: F401
from modules.pdf_to_image.core import PdfError, parse_page_range

RotateError = PdfToolError
ANGLES = (90, 180, 270)


def rotate(data: bytes, name: str, angle: int = 90, page_spec: str | None = None) -> tuple[str, bytes]:
    """Rotate the selected pages clockwise by angle; return (filename, pdf bytes)."""
    if angle not in ANGLES:
        raise RotateError('Angle must be 90, 180 or 270 degrees.')
    with open_pdf(data, name) as doc:
        try:
            pages = parse_page_range(page_spec, doc.page_count)
        except PdfError as exc:
            raise RotateError(str(exc)) from exc
        for p in pages:
            page = doc[p]
            page.set_rotation((page.rotation + angle) % 360)
        return f'{safe_stem(name, "document")}_rotated.pdf', save(doc)
