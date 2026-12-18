"""Make a PDF smaller by downsampling and re-encoding its images (pure logic, no UI).

The result is never larger than the original: if nothing could be saved, the original is returned.
"""
from __future__ import annotations

from dataclasses import dataclass

from modules.common import safe_stem
from modules.pdf_common import MAX_FILE_SIZE, PdfToolError, open_pdf, page_count  # noqa: F401

CompressError = PdfToolError
LEVELS = {  # level -> (images above this DPI are downsampled, target DPI, JPEG quality)
    'light': (220, 200, 85),
    'recommended': (165, 150, 72),
    'extreme': (110, 96, 50),
}


@dataclass
class Result:
    filename: str
    data: bytes
    kept_original: bool


def compress(data: bytes, name: str, level: str = 'recommended') -> Result:
    if level not in LEVELS:
        raise CompressError('Unknown compression level.')
    threshold, target, quality = LEVELS[level]
    filename = f'{safe_stem(name, "document")}_compressed.pdf'
    with open_pdf(data, name) as doc:
        doc.rewrite_images(dpi_threshold=threshold, dpi_target=target, quality=quality)
        new = doc.tobytes(garbage=4, deflate=True, deflate_images=True, deflate_fonts=True, clean=True)
    if len(new) >= len(data):
        return Result(filename, data, True)
    return Result(filename, new, False)
