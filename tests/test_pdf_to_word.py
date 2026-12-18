import io

import pymupdf as fitz
import pytest
from docx import Document
from PIL import Image

from modules.pdf_to_word import core


def text_pdf(n=3):
    doc = fitz.open()
    for i in range(n):
        page = doc.new_page()
        page.insert_text((72, 72), f'Heading {i + 1}', fontsize=18)
        page.insert_text((72, 110), f'Paragraph on page {i + 1}.', fontsize=11)
    return doc.tobytes()


def scanned_pdf():
    buf = io.BytesIO()
    Image.new('RGB', (600, 800), (240, 240, 240)).save(buf, 'PNG')
    doc = fitz.open()
    page = doc.new_page()
    page.insert_image(page.rect, stream=buf.getvalue())
    return doc.tobytes()


def docx_text(data):
    return '\n'.join(p.text for p in Document(io.BytesIO(data)).paragraphs)


def test_text_becomes_editable_paragraphs():
    r = core.convert(text_pdf(2), 'report.pdf')
    assert r.filename == 'report.docx' and r.pages == 2 and r.has_text
    text = docx_text(r.data)
    assert 'Heading 1' in text and 'Paragraph on page 2.' in text


def test_page_selection():
    text = docx_text(core.convert(text_pdf(3), 'a.pdf', '2').data)
    assert 'Heading 2' in text and 'Heading 1' not in text and 'Heading 3' not in text


def test_scanned_pdf_is_flagged_and_keeps_image():
    r = core.convert(scanned_pdf(), 'scan.pdf')
    assert not r.has_text
    assert len(Document(io.BytesIO(r.data)).inline_shapes) == 1


def test_errors():
    with pytest.raises(core.WordError, match='not a valid PDF'):
        core.convert(b'nope', 'x.pdf')
    with pytest.raises(core.WordError, match='Invalid page range'):
        core.convert(text_pdf(1), 'x.pdf', 'abc')
