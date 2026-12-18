"""Image compression (pure logic, no UI).

Levels (like iLovePDF): ringan (light), rekomendasi (recommended), ekstrem (extreme).
JPG/WEBP: re-encode at the level's quality. PNG: lossless optimise (ringan) or
256/128-colour quantisation (rekomendasi/ekstrem). Optional downscale to a max side.
The result is never larger than the original when nothing else was asked for.
"""
from __future__ import annotations

import io
import zipfile
from dataclasses import dataclass

from PIL import Image, ImageOps, UnidentifiedImageError

from modules.common import MB, safe_stem

MAX_FILE_SIZE = 100 * MB
ALLOWED_EXT = ('jpg', 'jpeg', 'png', 'webp', 'bmp', 'tif', 'tiff', 'gif')
LEVELS = {  # level -> (jpeg/webp quality, png colours or None for lossless)
    'ringan': (88, None),
    'rekomendasi': (75, 256),
    'ekstrem': (55, 128),
}
FORMATS = ('sama', 'jpg', 'webp', 'png')
_EXT = {'JPEG': 'jpg', 'PNG': 'png', 'WEBP': 'webp'}
_MIME = {'jpg': 'image/jpeg', 'png': 'image/png', 'webp': 'image/webp'}


class CompressError(Exception):
    """User-facing error (message in English)."""


@dataclass
class Result:
    filename: str
    data: bytes
    mime: str
    original_size: int
    width: int
    height: int
    kept_original: bool = False

    @property
    def saved_pct(self) -> float:
        if not self.original_size:
            return 0.0
        return max(0.0, (1 - len(self.data) / self.original_size) * 100)


def _has_alpha(img: Image.Image) -> bool:
    return img.mode in ('RGBA', 'LA', 'PA') or (img.mode == 'P' and 'transparency' in img.info)


def _flatten_white(img: Image.Image) -> Image.Image:
    if _has_alpha(img):
        rgba = img.convert('RGBA')
        bg = Image.new('RGB', rgba.size, (255, 255, 255))
        bg.paste(rgba, mask=rgba.getchannel('A'))
        return bg
    return img.convert('RGB') if img.mode != 'RGB' else img


def _target_ext(src_format: str, fmt: str) -> str:
    if fmt != 'sama':
        return fmt
    return _EXT.get(src_format, 'png')  # BMP/TIFF/GIF -> PNG (lossless, keeps transparency)


def compress(data: bytes, name: str, level: str = 'rekomendasi', max_side: int | None = None,
             fmt: str = 'sama') -> Result:
    if level not in LEVELS:
        raise CompressError('Unknown compression level.')
    if fmt not in FORMATS:
        raise CompressError('Unknown output format.')
    if max_side is not None and max_side < 16:
        raise CompressError('Maximum size is too small.')
    if len(data) > MAX_FILE_SIZE:
        raise CompressError(f'{name}: file is larger than 100 MB.')
    try:
        img = Image.open(io.BytesIO(data))
        img.load()
    except (UnidentifiedImageError, OSError) as exc:
        raise CompressError(f'{name}: not a supported image, or the file is damaged.') from exc

    src_format = (img.format or '').upper()
    icc = img.info.get('icc_profile')
    img = ImageOps.exif_transpose(img)  # metadata is dropped, so bake the rotation in
    resized = False
    if max_side and max(img.size) > max_side:
        img.thumbnail((max_side, max_side), Image.Resampling.LANCZOS)
        resized = True

    ext = _target_ext(src_format, fmt)
    quality, colours = LEVELS[level]
    buf = io.BytesIO()
    if ext == 'jpg':
        out = _flatten_white(img)
        out.save(buf, 'JPEG', quality=quality, optimize=True, progressive=True,
                 subsampling=0 if level == 'ringan' else 2, icc_profile=icc)
    elif ext == 'webp':
        out = img if img.mode in ('RGB', 'RGBA') else img.convert('RGBA' if _has_alpha(img) else 'RGB')
        out.save(buf, 'WEBP', quality=quality, method=6, icc_profile=icc)
    else:  # png
        out = img
        if out.mode not in ('RGB', 'RGBA', 'L', 'LA', 'P', '1'):
            out = out.convert('RGBA' if _has_alpha(out) else 'RGB')
        if colours and out.mode != 'P':
            method = Image.Quantize.FASTOCTREE if out.mode in ('RGBA', 'LA') else Image.Quantize.MEDIANCUT
            out = out.convert('RGBA' if out.mode == 'LA' else ('RGB' if out.mode in ('L', '1') else out.mode))
            out = out.quantize(colors=colours, method=method, dither=Image.Dither.FLOYDSTEINBERG)
        out.save(buf, 'PNG', optimize=True)
    new = buf.getvalue()

    stem = safe_stem(name, 'image')
    same_format = _EXT.get(src_format) == ext
    if len(new) >= len(data) and same_format and not resized:
        # Re-encoding did not help: hand back the original bytes unchanged.
        return Result(f'{stem}_compressed.{ext}', data, _MIME[ext], len(data), img.width, img.height,
                      kept_original=True)
    return Result(f'{stem}_compressed.{ext}', new, _MIME[ext], len(data), img.width, img.height)


def bundle(results: list[Result], zip_name: str = 'compressed_images.zip') -> tuple[str, bytes, str]:
    """One result -> the image itself; several -> a ZIP with unique names."""
    if not results:
        raise CompressError('Add at least one image.')
    if len(results) == 1:
        r = results[0]
        return r.filename, r.data, r.mime
    buf = io.BytesIO()
    used: set[str] = set()
    with zipfile.ZipFile(buf, 'w', zipfile.ZIP_STORED) as zf:
        for r in results:
            stem, ext = r.filename.rsplit('.', 1)
            fname, n = r.filename, 2
            while fname in used:
                fname, n = f'{stem}_{n}.{ext}', n + 1
            used.add(fname)
            zf.writestr(fname, r.data)
    return zip_name, buf.getvalue(), 'application/zip'
