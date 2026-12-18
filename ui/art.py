"""Hand-built SVG illustrations: paper documents with a folded corner, a soft tinted
shadow, the format's symbol inside, and an arrow for the conversion.

Pure strings, rendered with ui.html, so everything stays offline.
"""
from __future__ import annotations

STROKE = '#c9ced6'
ARROW = '#9aa1ac'
TINT = {'word': '#dbeafe', 'pdf': '#fde2e4', 'image': '#ffedd5', 'sheet': '#dcfce7', 'csv': '#e2e8f0'}

# document outline in a 60 x 76 box (folded top-right corner)
_DOC = 'M8 2h30l20 20v46a6 6 0 0 1-6 6H8a6 6 0 0 1-6-6V8a6 6 0 0 1 6-6z'
_FOLD = 'M38 2v14a6 6 0 0 0 6 6h14'


def _glyph(kind: str) -> str:
    if kind == 'pdf':
        return ('<rect x="12" y="30" width="22" height="3.5" rx="1.75" fill="#e5e7eb"/>'
                '<rect x="12" y="37" width="30" height="3.5" rx="1.75" fill="#e5e7eb"/>'
                '<rect x="9" y="46" width="34" height="16" rx="4" fill="#dc2626"/>'
                '<text x="26" y="58" text-anchor="middle" font-family="Roboto, Arial, sans-serif" '
                'font-weight="700" font-size="11" fill="#fff">PDF</text>')
    if kind == 'word':
        return ('<rect x="12" y="28" width="34" height="3.5" rx="1.75" fill="#bfdbfe"/>'
                '<rect x="12" y="35" width="26" height="3.5" rx="1.75" fill="#bfdbfe"/>'
                '<rect x="7" y="46" width="38" height="16" rx="4" fill="#2563eb"/>'
                '<text x="26" y="58" text-anchor="middle" font-family="Roboto, Arial, sans-serif" '
                'font-weight="700" font-size="10.5" fill="#fff">DOCX</text>')
    if kind == 'image':
        return ('<rect x="12" y="28" width="34" height="28" rx="4" fill="#fff7ed" stroke="#f59e0b" stroke-width="2.5"/>'
                '<circle cx="37" cy="36" r="3.5" fill="#f59e0b"/>'
                '<path d="M14 53l9-10 7 7 5-5 9 8z" fill="#fb923c"/>')
    if kind == 'sheet':
        return ('<rect x="11" y="27" width="36" height="31" rx="3" fill="#dcfce7" stroke="#16a34a" stroke-width="2.5"/>'
                '<path d="M11 35h36M11 42.5h36M11 50h36M23 27v31M35 27v31" stroke="#16a34a" stroke-width="2"/>')
    if kind == 'csv':
        return ('<rect x="12" y="28" width="30" height="3.5" rx="1.75" fill="#cbd5e1"/>'
                '<rect x="12" y="35" width="24" height="3.5" rx="1.75" fill="#cbd5e1"/>'
                '<rect x="9" y="46" width="34" height="16" rx="4" fill="#475569"/>'
                '<text x="26" y="58" text-anchor="middle" font-family="Roboto, Arial, sans-serif" '
                'font-weight="700" font-size="11" fill="#fff">CSV</text>')
    raise ValueError(kind)


def doc(kind: str, x: float, y: float, scale: float = 1.0, rotate: float = 0) -> str:
    """One document (60 x 76 units at scale 1) with its tinted shadow."""
    rot = f' rotate({rotate} 30 38)' if rotate else ''
    return (f'<g transform="translate({x} {y}) scale({scale}){rot}">'
            f'<path d="{_DOC}" transform="translate(-6 6)" fill="{TINT[kind]}"/>'
            f'<path d="{_DOC}" fill="#fff" stroke="{STROKE}" stroke-width="3" stroke-linejoin="round"/>'
            f'<path d="{_FOLD}" fill="none" stroke="{STROKE}" stroke-width="3" stroke-linejoin="round"/>'
            f'{_glyph(kind)}</g>')


def _arrow(x: float, y: float) -> str:
    return (f'<path d="M{x} {y}h30m-9-9 9 9-9 9" fill="none" stroke="{ARROW}" '
            'stroke-width="4" stroke-linecap="round" stroke-linejoin="round"/>')


def _frame(x: float, y: float, w: float, h: float) -> str:
    """Dashed selection box with corner handles, for the resize scene."""
    handles = ''.join(f'<rect x="{cx - 4}" y="{cy - 4}" width="8" height="8" rx="2" fill="#fff" '
                      f'stroke="#2563eb" stroke-width="2.5"/>'
                      for cx in (x, x + w) for cy in (y, y + h))
    return (f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="4" fill="none" stroke="#2563eb" '
            f'stroke-width="2.5" stroke-dasharray="6 5"/>{handles}')


def _svg(body: str, width: str, view: str = '0 0 220 116') -> str:
    return (f'<svg viewBox="{view}" width="{width}" role="img" aria-hidden="true" '
            f'xmlns="http://www.w3.org/2000/svg" style="display:block;overflow:visible">{body}</svg>')


SCENES = {
    'pdf_to_image': lambda: doc('pdf', 26, 14, 1.3) + _arrow(108, 65)
    + doc('image', 150, 8, 0.95, 8) + doc('image', 140, 26, 0.95),
    'image_to_pdf': lambda: doc('image', 30, 8, 0.95, -8) + doc('image', 20, 26, 0.95)
    + _arrow(96, 65) + doc('pdf', 140, 14, 1.3),
    'csv_to_excel': lambda: doc('csv', 26, 14, 1.3) + _arrow(108, 65) + doc('sheet', 142, 14, 1.3),
    'merge_pdf': lambda: doc('pdf', 30, 4, 0.95, -8) + doc('pdf', 20, 24, 0.95)
    + _arrow(96, 65) + doc('pdf', 140, 14, 1.3),
    'split_pdf': lambda: doc('pdf', 22, 14, 1.3) + _arrow(104, 65)
    + doc('pdf', 136, 24, 0.8) + doc('pdf', 174, 24, 0.8),
    'rotate_pdf': lambda: doc('pdf', 26, 14, 1.3) + _arrow(108, 65) + doc('pdf', 152, 22, 1.0, 90),
    'compress_pdf': lambda: doc('pdf', 22, 10, 1.4) + _arrow(112, 65) + doc('pdf', 156, 38, 0.8),
    'pdf_to_word': lambda: doc('pdf', 26, 14, 1.3) + _arrow(108, 65) + doc('word', 142, 14, 1.3),
    'image_compress': lambda: doc('image', 22, 10, 1.4) + _arrow(112, 65) + doc('image', 156, 38, 0.8),
    'image_resize': lambda: doc('image', 30, 32, 0.8) + _arrow(94, 65)
    + doc('image', 150, 10, 1.25) + _frame(136, 4, 90, 108),
    'excel_to_csv': lambda: doc('sheet', 26, 14, 1.3) + _arrow(108, 65) + doc('csv', 142, 14, 1.3),
}


def scene(name: str, width: str = '100%') -> str:
    return _svg(SCENES[name](), width)


def file_icon(kind: str, width: str = '34px') -> str:
    """Single small document for file rows."""
    return _svg(doc(kind, 8, 2, 1.0), width, '0 0 66 82')


def logo(width: str = '30px') -> str:
    """App mark: two stacked documents, outline in the primary blue."""
    blue = '#2563eb'
    back = f'<path d="{_DOC}" transform="translate(4 0) scale(.8) rotate(-10 30 38)" fill="#dbeafe" stroke="{blue}" stroke-width="4"/>'
    front = (f'<g transform="translate(18 10) scale(.8)"><path d="{_DOC}" fill="#fff" stroke="{blue}" stroke-width="4" '
             f'stroke-linejoin="round"/><path d="{_FOLD}" fill="none" stroke="{blue}" stroke-width="4" '
             f'stroke-linejoin="round"/><path d="M14 40h30M14 50h22" stroke="{blue}" stroke-width="4" '
             'stroke-linecap="round"/></g>')
    return _svg(back + front, width, '0 0 70 76')
