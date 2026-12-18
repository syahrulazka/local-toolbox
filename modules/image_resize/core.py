"""Image resizing (pure logic, no UI).

Two ways to give the new size:
- percent: scale both sides by the same factor (1-400 %).
- pixels: width and/or height. With keep_ratio the image fits inside the box and is never
  distorted (one side given: the other follows). Without keep_ratio it is stretched to the
  exact size; a side left empty keeps its original length.
The format stays the same (BMP/TIFF/GIF become PNG, like Compress images). Photos are
turned upright first, because the EXIF rotation tag is not kept.
"""
from __future__ import annotations

import io
from dataclasses import dataclass

from PIL import Image, ImageOps, UnidentifiedImageError

from modules.common import safe_stem
from modules.image_compress.core import ALLOWED_EXT, MAX_FILE_SIZE, _flatten_white, _has_alpha  # noqa: F401
from modules.image_compress.core import bundle as _bundle

MAX_PERCENT = 400
MAX_SIDE = 20_000
MAX_PIXELS = 100_000_000
JPEG_QUALITY = 92
_EXT = {'JPEG': 'jpg', 'PNG': 'png', 'WEBP': 'webp'}
_MIME = {'jpg': 'image/jpeg', 'png': 'image/png', 'webp': 'image/webp'}


class ResizeError(Exception):
    """User-facing error (message in English)."""


@dataclass
class Result:
    filename: str
    data: bytes
    mime: str
    old_size: tuple[int, int]
    new_size: tuple[int, int]


def target_size(size: tuple[int, int], *, percent: float | None = None, width: int | None = None,
                height: int | None = None, keep_ratio: bool = True) -> tuple[int, int]:
    """New (width, height) for an image of `size`. Raises ResizeError for unusable input."""
    w, h = size
    if percent is not None:
        if not 1 <= percent <= MAX_PERCENT:
            raise ResizeError(f'Percentage must be between 1 and {MAX_PERCENT}.')
        new = (round(w * percent / 100), round(h * percent / 100))
    else:
        if not width and not height:
            raise ResizeError('Enter a width, a height, or both.')
        if (width is not None and width < 1) or (height is not None and height < 1):
            raise ResizeError('Width and height must be at least 1 pixel.')
        if keep_ratio:
            scale = min(width / w if width else float('inf'), height / h if height else float('inf'))
            new = (round(w * scale), round(h * scale))
        else:
            new = (width or w, height or h)
    new = (max(1, new[0]), max(1, new[1]))
    if max(new) > MAX_SIDE or new[0] * new[1] > MAX_PIXELS:
        raise ResizeError(f'The new size is too large (at most {MAX_SIDE:,} px per side, '
                          f'{MAX_PIXELS // 1_000_000} megapixels).')
    return new


def resize(data: bytes, name: str, *, percent: float | None = None, width: int | None = None,
           height: int | None = None, keep_ratio: bool = True) -> Result:
    if len(data) > MAX_FILE_SIZE:
        raise ResizeError(f'{name}: file is larger than 100 MB.')
    try:
        img = Image.open(io.BytesIO(data))
        img.load()
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError) as exc:
        raise ResizeError(f'{name}: not a supported image, or the file is damaged.') from exc

    src_format = (img.format or '').upper()
    icc = img.info.get('icc_profile')
    img = ImageOps.exif_transpose(img)
    old = img.size
    new = target_size(old, percent=percent, width=width, height=height, keep_ratio=keep_ratio)
    if new != old:
        if img.mode not in ('RGB', 'RGBA', 'L', 'LA'):  # palette / 1-bit / CMYK: resample cleanly
            img = img.convert('RGBA' if _has_alpha(img) else 'RGB')
        img = img.resize(new, Image.Resampling.LANCZOS, reducing_gap=3.0)

    ext = _EXT.get(src_format, 'png')
    buf = io.BytesIO()
    if ext == 'jpg':
        _flatten_white(img).save(buf, 'JPEG', quality=JPEG_QUALITY, optimize=True, subsampling=0,
                                 icc_profile=icc)
    elif ext == 'webp':
        out = img if img.mode in ('RGB', 'RGBA') else img.convert('RGBA' if _has_alpha(img) else 'RGB')
        out.save(buf, 'WEBP', quality=JPEG_QUALITY, method=6, icc_profile=icc)
    else:
        out = img if img.mode in ('RGB', 'RGBA', 'L', 'LA', 'P', '1') else img.convert('RGBA')
        out.save(buf, 'PNG', optimize=True, icc_profile=icc)
    stem = safe_stem(name, 'image')
    return Result(f'{stem}_resized.{ext}', buf.getvalue(), _MIME[ext], old, new)


def bundle(results: list[Result]) -> tuple[str, bytes, str]:
    """One result -> the image itself; several -> resized_images.zip."""
    if not results:
        raise ResizeError('Add at least one image.')
    return _bundle(results, 'resized_images.zip')
