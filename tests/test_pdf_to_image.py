import io
import zipfile

import pymupdf as fitz
import pytest
from PIL import Image

from modules.pdf_to_image import core


def make_pdf(pages=5, password=None):
    doc = fitz.open()
    for i in range(pages):
        page = doc.new_page(width=200, height=300)
        page.insert_text((20, 50), f'Halaman {i + 1}')
    kw = {}
    if password:
        kw = dict(encryption=fitz.PDF_ENCRYPT_AES_256, user_pw=password, owner_pw=password + 'x')
    data = doc.tobytes(**kw)
    doc.close()
    return data


@pytest.mark.parametrize('spec,expected', [
    ('', [0, 1, 2, 3, 4, 5, 6, 7, 8, 9]),
    ('1-3, 5', [0, 1, 2, 4]),
    ('4-', [3, 4, 5, 6, 7, 8, 9]),
    ('-2', [0, 1]),
    ('3', [2]),
    ('2,2, 1-2', [0, 1]),
    ('8-20', [7, 8, 9]),
    (' 1 - 2 ', [0, 1]),
])
def test_parse_page_range(spec, expected):
    assert core.parse_page_range(spec, 10) == expected


@pytest.mark.parametrize('spec', ['abc', '3-1', '0', '11', '-', '1-2-3', '1.5'])
def test_parse_page_range_invalid(spec):
    with pytest.raises(core.PdfError):
        core.parse_page_range(spec, 10)


def test_single_page_png_name_and_dpi():
    res = core.convert(make_pdf(3), 'laporan.pdf', fmt='png', dpi=150, page_spec='2')
    assert res.filename == 'laporan_page002.png'
    assert res.mime == 'image/png'
    img = Image.open(io.BytesIO(res.data))
    assert img.format == 'PNG'
    # 200pt wide at 150 dpi -> ~417 px
    assert abs(img.width - round(200 * 150 / 72)) <= 1


def test_multi_page_zip_jpg():
    res = core.convert(make_pdf(5), 'Laporan Akhir.pdf', fmt='jpg', dpi=72, quality=60, page_spec='1-3, 5')
    assert res.filename.endswith('.zip') and res.count == 4
    with zipfile.ZipFile(io.BytesIO(res.data)) as zf:
        names = zf.namelist()
        assert names == ['Laporan_Akhir_page001.jpg', 'Laporan_Akhir_page002.jpg',
                         'Laporan_Akhir_page003.jpg', 'Laporan_Akhir_page005.jpg']
        assert Image.open(io.BytesIO(zf.read(names[0]))).format == 'JPEG'


def test_jpg_quality_affects_size():
    pdf = make_pdf(1)
    lo = core.convert(pdf, 'a.pdf', fmt='jpg', dpi=150, quality=50).data
    hi = core.convert(pdf, 'a.pdf', fmt='jpg', dpi=150, quality=100).data
    assert len(hi) > len(lo)


def test_invalid_options():
    pdf = make_pdf(1)
    with pytest.raises(core.PdfError):
        core.convert(pdf, 'a.pdf', dpi=96)
    with pytest.raises(core.PdfError):
        core.convert(pdf, 'a.pdf', fmt='gif')
    with pytest.raises(core.PdfError):
        core.convert(pdf, 'a.pdf', fmt='jpg', quality=40)


def test_password_flow():
    pdf = make_pdf(2, password='rahasia')
    assert core.needs_password(pdf)
    with pytest.raises(core.PasswordRequired):
        core.convert(pdf, 'a.pdf')
    with pytest.raises(core.WrongPassword):
        core.convert(pdf, 'a.pdf', password='salah')
    res = core.convert(pdf, 'a.pdf', password='rahasia')
    assert res.count == 2


def test_not_a_pdf():
    with pytest.raises(core.PdfError):
        core.convert(b'hello world', 'x.pdf')


def test_thumbnails_limited_to_12():
    thumbs = core.thumbnails(make_pdf(15))
    assert [n for n, _ in thumbs] == list(range(1, 13))
    assert Image.open(io.BytesIO(thumbs[0][1])).width == 160
