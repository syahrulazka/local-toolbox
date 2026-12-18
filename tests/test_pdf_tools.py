"""Core tests for split, rotate and compress PDF."""
import io
import zipfile

import pymupdf as fitz
import pytest
from PIL import Image

from modules.compress_pdf import core as compress
from modules.rotate_pdf import core as rotate
from modules.split_pdf import core as split


def make_pdf(n=5, password=None):
    doc = fitz.open()
    for i in range(n):
        doc.new_page(width=200, height=300).insert_text((20, 50), f'P{i + 1}')
    kw = dict(encryption=fitz.PDF_ENCRYPT_AES_256, user_pw=password, owner_pw='o') if password else {}
    return doc.tobytes(**kw)


def texts(data):
    with fitz.open(stream=data, filetype='pdf') as doc:
        return [p.get_text().strip() for p in doc]


# ---------------------------------------------------------------- split
def test_split_extract_selected_pages():
    name, data, mime = split.split(make_pdf(5), 'report.pdf', '1-2, 5', 'extract')
    assert name == 'report_pages.pdf' and mime == 'application/pdf'
    assert texts(data) == ['P1', 'P2', 'P5']


def test_split_each_page_to_zip():
    name, data, mime = split.split(make_pdf(3), 'report.pdf', '', 'each')
    assert name == 'report_split.zip' and mime == 'application/zip'
    with zipfile.ZipFile(io.BytesIO(data)) as zf:
        assert zf.namelist() == ['report_page001.pdf', 'report_page002.pdf', 'report_page003.pdf']
        assert texts(zf.read('report_page002.pdf')) == ['P2']


def test_split_errors():
    with pytest.raises(split.SplitError, match='Invalid page range'):
        split.split(make_pdf(3), 'a.pdf', 'abc')
    with pytest.raises(split.SplitError, match='past the last page'):
        split.split(make_pdf(3), 'a.pdf', '9')
    with pytest.raises(split.SplitError, match='password-protected'):
        split.split(make_pdf(2, password='x'), 'a.pdf')


# ---------------------------------------------------------------- rotate
def test_rotate_selected_pages_only():
    name, data = rotate.rotate(make_pdf(3), 'scan.pdf', 90, '2')
    assert name == 'scan_rotated.pdf'
    with fitz.open(stream=data, filetype='pdf') as doc:
        assert [p.rotation for p in doc] == [0, 90, 0]


def test_rotate_adds_to_existing_rotation():
    _, once = rotate.rotate(make_pdf(1), 'a.pdf', 270)
    _, twice = rotate.rotate(once, 'a.pdf', 180)
    with fitz.open(stream=twice, filetype='pdf') as doc:
        assert doc[0].rotation == 90


def test_rotate_errors():
    with pytest.raises(rotate.RotateError):
        rotate.rotate(make_pdf(1), 'a.pdf', 45)
    with pytest.raises(rotate.RotateError):
        rotate.rotate(b'nope', 'a.pdf')


# ---------------------------------------------------------------- compress
def photo_pdf():
    """A PDF with a big, high-quality photo placed small (lots of DPI to remove)."""
    img = Image.effect_noise((2400, 1800), 40).convert('RGB')
    buf = io.BytesIO()
    img.save(buf, 'JPEG', quality=98)
    doc = fitz.open()
    page = doc.new_page(width=300, height=225)
    page.insert_image(page.rect, stream=buf.getvalue())
    return doc.tobytes()


def test_compress_makes_photo_pdf_smaller_and_levels_are_ordered():
    src = photo_pdf()
    sizes = {lvl: len(compress.compress(src, 'scan.pdf', lvl).data) for lvl in compress.LEVELS}
    assert sizes['extreme'] < sizes['recommended'] < sizes['light'] < len(src)
    r = compress.compress(src, 'scan.pdf')
    assert r.filename == 'scan_compressed.pdf' and not r.kept_original
    assert texts(r.data) == ['']  # still a valid one-page PDF


def test_compress_never_larger():
    src = make_pdf(1)  # text only, nothing to shrink
    r = compress.compress(src, 'a.pdf', 'light')
    assert len(r.data) <= len(src)


def test_compress_errors():
    with pytest.raises(compress.CompressError):
        compress.compress(make_pdf(1), 'a.pdf', 'huge')
    with pytest.raises(compress.CompressError, match='password-protected'):
        compress.compress(make_pdf(1, password='x'), 'a.pdf')
