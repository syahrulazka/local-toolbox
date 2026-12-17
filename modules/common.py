"""Shared helpers for all tools."""
from __future__ import annotations

import re
from pathlib import PurePath

MB = 1024 * 1024


def safe_stem(filename: str, default: str = 'file') -> str:
    """Return a filesystem-safe file stem derived from an uploaded filename."""
    stem = PurePath(filename or '').stem
    stem = re.sub(r'[^\w\-]+', '_', stem, flags=re.UNICODE).strip('_.')
    return stem[:80] or default


# ---------------------------------------------------------------- UI helpers
async def read_upload(e) -> tuple[str, bytes]:
    """Return (filename, bytes) from a NiceGUI upload event (supports NiceGUI 2.x and 3.x)."""
    f = getattr(e, 'file', None)
    if f is not None:  # NiceGUI >= 3
        data = f.read()
        if hasattr(data, '__await__'):
            data = await data
        return f.name, data
    return e.name, e.content.read()  # NiceGUI 2.x


def send_download(data: bytes, filename: str, mime: str = 'application/octet-stream') -> None:
    from nicegui import ui
    if hasattr(ui.download, 'content'):
        ui.download.content(data, filename, mime)
    else:
        ui.download(data, filename, mime)


def human_size(n: int) -> str:
    for unit in ('B', 'KB', 'MB', 'GB'):
        if n < 1024 or unit == 'GB':
            return f'{n:.0f} {unit}' if unit == 'B' else f'{n:.1f} {unit}'
        n /= 1024
    return f'{n} B'


def plural(n: int, word: str) -> str:
    """'1 page', '3 pages'."""
    return f'{n} {word}' + ('' if n == 1 else 's')


def data_url(data: bytes, mime: str = 'image/png') -> str:
    import base64
    return f'data:{mime};base64,' + base64.b64encode(data).decode('ascii')
