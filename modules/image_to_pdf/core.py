"""Images -> one PDF (pure logic, no UI).

* EXIF orientation is honoured.
* Transparent areas are flattened onto white.
* JPEGs whose orientation is a pure rotation (EXIF 1/3/6/8) are embedded
  byte-for-byte (no recompression); the rotation is applied by the PDF.
"""
from __future__ import annotations

import io
from dataclasses import dataclass

import pymupdf as fitz
from PIL import Image, ImageOps, UnidentifiedImageError

from modules.common import MB

MAX_FILE_SIZE = 100 * MB
ALLOWED_EXT = ('jpg', 'jpeg', 'png', 'webp', 'bmp', 'gif', 'tif', 'tiff')
A4 = (595.28, 841.89)  # points
DEFAULT_DPI = 96
# EXIF orientation -> clockwise degrees needed to display upright (rotation only)
_ROTATION_ONLY = {1: 0, 3: 180, 6: 90, 8: 270}


class ImageError(Exception):
    """User-facing error (message in English)."""


@dataclass
class _Prepared:
    stream: bytes
    width: int          # displayed (upright) size in px
    height: int
    dpi: tuple[float, float]
    rotate_cw: int = 0  # rotation the PDF must apply to the embedded stream


def _dpi(img: Image.Image) -> tuple[float, float]:
    d = img.info.get('dpi')
    try:
        x, y = float(d[0]), float(d[1])
        if x >= 10 and y >= 10:
            return x, y
    except (TypeError, ValueError, IndexError):
        pass
    return float(DEFAULT_DPI), float(DEFAULT_DPI)


def _flatten(img: Image.Image) -> Image.Image:
    """Return an RGB/L image with any transparency composited onto white."""
    if img.mode in ('RGBA', 'LA') or (img.mode == 'P' and 'transparency' in img.info) \
            or (img.mode in ('RGB', 'L') and 'transparency' in img.info):
        rgba = img.convert('RGBA')
        bg = Image.new('RGB', rgba.size, (255, 255, 255))
        bg.paste(rgba, mask=rgba.getchannel('A'))
        return bg
    if img.mode in ('L', 'RGB'):
        return img
    if img.mode == '1':
        return img.convert('L')
    return img.convert('RGB')


def _encode(img: Image.Image, lossy_source: bool) -> bytes:
    buf = io.BytesIO()
    if lossy_source:
        img.save(buf, 'JPEG', quality=95, subsampling=0)
    else:
        img.save(buf, 'PNG', optimize=False)
    return buf.getvalue()


def prepare(data: bytes, name: str = '') -> list[_Prepared]:
    """Turn one uploaded file into one or more embeddable images (TIFF may have pages)."""
    if len(data) > MAX_FILE_SIZE:
        raise ImageError(f'{name}: file is larger than 100 MB.')
    try:
        img = Image.open(io.BytesIO(data))
        img.load()
    except (UnidentifiedImageError, OSError) as exc:
        raise ImageError(f'{name}: not a supported image, or the file is damaged.') from exc

    fmt = (img.format or '').upper()
    dpi = _dpi(img)

    if fmt == 'JPEG' and img.mode in ('RGB', 'L'):
        orientation = img.getexif().get(0x0112, 1)
        if orientation in _ROTATION_ONLY:
            rot = _ROTATION_ONLY[orientation]
            w, h = img.size if rot in (0, 180) else img.size[::-1]
            return [_Prepared(data, w, h, dpi, rot)]

    frames = []
    n = getattr(img, 'n_frames', 1) if fmt == 'TIFF' else 1
    for i in range(n):
        img.seek(i)
        frame = ImageOps.exif_transpose(img.copy())
        frame = _flatten(frame)
        stream = _encode(frame, lossy_source=fmt in ('JPEG', 'WEBP') and frame.mode == 'RGB')
        frames.append(_Prepared(stream, frame.width, frame.height, _dpi(img) if i else dpi))
    return frames


def _page_size(item: _Prepared, page_size: str, orientation: str) -> tuple[float, float]:
    if page_size == 'original':
        return item.width * 72.0 / item.dpi[0], item.height * 72.0 / item.dpi[1]
    w, h = A4
    if orientation == 'landscape' or (orientation == 'auto' and item.width > item.height):
        w, h = h, w
    return w, h


def images_to_pdf(files: list[tuple[str, bytes]], page_size: str = 'original',
                  orientation: str = 'portrait', margin_mm: float = 0) -> bytes:
    """Build a PDF from (name, bytes) images, one image per page, in the given order."""
    if not files:
        raise ImageError('Add at least one image.')
    if page_size not in ('original', 'a4'):
        raise ImageError('Unknown page size.')
    if orientation not in ('portrait', 'landscape', 'auto'):
        raise ImageError('Unknown orientation.')
    margin = max(0.0, float(margin_mm)) * 72.0 / 25.4

    doc = fitz.open()
    for name, data in files:
        for item in prepare(data, name):
            pw, ph = _page_size(item, page_size, orientation)
            m = margin if page_size == 'a4' else 0.0
            box_w, box_h = pw - 2 * m, ph - 2 * m
            if box_w <= 10 or box_h <= 10:
                raise ImageError('The margin is too large for this page size.')
            scale = min(box_w / item.width, box_h / item.height)
            iw, ih = item.width * scale, item.height * scale
            x0, y0 = (pw - iw) / 2, (ph - ih) / 2
            page = doc.new_page(width=pw, height=ph)
            # PyMuPDF's `rotate` turns the image counter-clockwise.
            page.insert_image(fitz.Rect(x0, y0, x0 + iw, y0 + ih), stream=item.stream,
                              rotate=(360 - item.rotate_cw) % 360, keep_proportion=False)
    out = doc.tobytes(garbage=3, deflate=True)
    doc.close()
    return out


def thumbnail(data: bytes, size: int = 96) -> bytes:
    """Small upright PNG preview for the UI."""
    try:
        img = Image.open(io.BytesIO(data))
        img = ImageOps.exif_transpose(img)
        img = _flatten(img)
        img.thumbnail((size, size))
        buf = io.BytesIO()
        img.save(buf, 'PNG')
        return buf.getvalue()
    except (UnidentifiedImageError, OSError) as exc:
        raise ImageError('Not a supported image, or the file is damaged.') from exc
