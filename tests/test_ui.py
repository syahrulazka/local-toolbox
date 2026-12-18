"""UI smoke tests: simulated upload -> click -> download, via NiceGUI's User fixture."""
import io
import zipfile

import pymupdf as fitz
from nicegui import ui
from nicegui.elements.upload_files import SmallFileUpload
from nicegui.testing import User
from openpyxl import load_workbook
from PIL import Image


async def upload(user: User, name: str, data: bytes, mime: str) -> None:
    el = next(iter(user.find(ui.upload).elements))
    await el.handle_uploads([SmallFileUpload(name, mime, data)])


def pdf_bytes(pages=3):
    doc = fitz.open()
    for i in range(pages):
        doc.new_page(width=200, height=300).insert_text((20, 50), f'Hal {i + 1}')
    return doc.tobytes()


def png_bytes(color):
    buf = io.BytesIO()
    Image.new('RGB', (60, 40), color).save(buf, 'PNG')
    return buf.getvalue()


async def test_home_cards_and_search(user: User):
    await user.open('/')
    await user.should_see('What do you want to do?')
    for title in ('Merge PDF', 'Split PDF', 'Compress PDF', 'Rotate PDF', 'PDF to Word', 'PDF to image', 'Image to PDF', 'CSV to Excel', 'Excel to CSV', 'Compress images', 'Resize image'):
        await user.should_see(title)
    user.find(ui.input).type('excel')
    await user.should_see(marker='card/csv-to-excel')
    await user.should_not_see(marker='card/compress-images')
    user.find(ui.input).clear().type('zzz')
    await user.should_see('No tools match')


async def test_empty_page_shows_only_picker(user: User):
    await user.open('/pdf-to-image')
    await user.should_see(ui.upload)
    await user.should_not_see('Convert to images')
    await user.should_not_see('Download')


async def test_pdf_error_is_notified(user: User):
    await user.open('/pdf-to-image')
    await upload(user, 'rusak.pdf', b'bukan pdf', 'application/pdf')
    await user.should_see('This is not a valid PDF, or the file is damaged.')


async def test_pdf_to_image_flow(user: User):
    await user.open('/pdf-to-image')
    await upload(user, 'laporan.pdf', pdf_bytes(3), 'application/pdf')
    await user.should_see('3 pages')
    user.find('Convert to images').click()
    await user.should_see('Download')
    user.find('Download').click()
    resp = await user.download.next()
    with zipfile.ZipFile(io.BytesIO(resp.content)) as zf:
        assert zf.namelist() == [f'laporan_page00{i}.png' for i in (1, 2, 3)]


async def test_pdf_to_image_password(user: User):
    doc = fitz.open()
    doc.new_page()
    locked = doc.tobytes(encryption=fitz.PDF_ENCRYPT_AES_256, user_pw='abc', owner_pw='xyz')
    await user.open('/pdf-to-image')
    await upload(user, 'kunci.pdf', locked, 'application/pdf')
    await user.should_see('PDF password')
    user.find('PDF password').type('abc')
    user.find('Unlock').click()
    await user.should_see('1 page')
    user.find('Convert to images').click()
    await user.should_see('Download')
    user.find('Download').click()
    resp = await user.download.next()
    assert Image.open(io.BytesIO(resp.content)).format == 'PNG'


async def test_image_to_pdf_reorder_and_download(user: User):
    await user.open('/image-to-pdf')
    await upload(user, 'merah.png', png_bytes((255, 0, 0)), 'image/png')
    await upload(user, 'biru.png', png_bytes((0, 0, 255)), 'image/png')
    await user.should_see('2 images')
    user.find(marker='turun-0').click()  # move merah below biru
    user.find('Create PDF').click()
    await user.should_see('Download')
    user.find('Download').click()
    resp = await user.download.next()
    with fitz.open(stream=resp.content, filetype='pdf') as doc:
        assert doc.page_count == 2
        pix = doc[0].get_pixmap()
        assert pix.pixel(5, 5) == (0, 0, 255)


async def test_csv_to_excel_two_files(user: User):
    await user.open('/csv-to-excel')
    await upload(user, 'a.csv', b'nik;nilai\n3201234567890001;1.234,50\n', 'text/csv')
    await upload(user, 'b.csv', b'kode,x\n007,5\n', 'text/csv')
    await user.should_see('semicolon separated')
    user.find('Convert to Excel').click()
    await user.should_see('Download')
    user.find('Download').click()
    resp = await user.download.next()
    wb = load_workbook(io.BytesIO(resp.content))
    assert wb.sheetnames == ['a', 'b']
    assert wb['a']['A2'].value == '3201234567890001' and wb['a']['B2'].value == 1234.5
    assert wb['b']['A2'].value == '007'


async def test_image_to_pdf_remove(user: User):
    await user.open('/image-to-pdf')
    await upload(user, 'merah.png', png_bytes((255, 0, 0)), 'image/png')
    await upload(user, 'biru.png', png_bytes((0, 0, 255)), 'image/png')
    await user.should_see('2 images')
    user.find(marker='hapus-0').click()
    await user.should_see('1 image')
    user.find('Create PDF').click()
    await user.should_see('Download')
    user.find('Download').click()
    resp = await user.download.next()
    with fitz.open(stream=resp.content, filetype='pdf') as doc:
        assert doc.page_count == 1
        assert doc[0].get_pixmap().pixel(5, 5) == (0, 0, 255)


async def test_image_compress_flow(user: User):
    big = io.BytesIO()
    Image.effect_noise((600, 400), 60).convert('RGB').save(big, 'JPEG', quality=98)
    await user.open('/compress-images')
    await upload(user, 'foto.jpg', big.getvalue(), 'image/jpeg')
    await user.should_see('foto.jpg')
    user.find(kind=ui.button, content='Compress images').click()
    await user.should_see('After')
    user.find('Download').click()
    resp = await user.download.next()
    assert Image.open(io.BytesIO(resp.content)).format == 'JPEG'
    assert len(resp.content) < len(big.getvalue())


async def test_merge_pdf_flow(user: User):
    def one_page(text):
        doc = fitz.open()
        doc.new_page().insert_text((50, 50), text)
        return doc.tobytes()
    await user.open('/merge-pdf')
    await upload(user, 'a.pdf', one_page('first'), 'application/pdf')
    await upload(user, 'b.pdf', one_page('second'), 'application/pdf')
    await user.should_see('2 files')
    user.find(marker='turun-0').click()  # b.pdf first
    user.find(kind=ui.button, content='Merge PDF').click()
    await user.should_see('Download')
    user.find('Download').click()
    resp = await user.download.next()
    with fitz.open(stream=resp.content, filetype='pdf') as doc:
        assert [p.get_text().strip() for p in doc] == ['second', 'first']


async def test_split_rotate_compress_pages(user: User):
    """Each single-PDF tool: upload -> action -> result -> download a valid file."""
    src = pdf_bytes(3)
    for route, action, check in (
        ('/split-pdf', 'Split PDF', lambda b: fitz.open(stream=b, filetype='pdf').page_count == 3),
        ('/rotate-pdf', 'Rotate PDF', lambda b: [p.rotation for p in fitz.open(stream=b, filetype='pdf')] == [90] * 3),
        ('/compress-pdf', 'Compress PDF', lambda b: fitz.open(stream=b, filetype='pdf').page_count == 3),
    ):
        await user.open(route)
        await upload(user, 'doc.pdf', src, 'application/pdf')
        await user.should_see('3 pages')
        user.find(kind=ui.button, content=action).click()
        await user.should_see('Download')
        user.find('Download').click()
        resp = await user.download.next()
        assert check(resp.content), route


async def test_pdf_to_word_flow(user: User):
    from docx import Document
    await user.open('/pdf-to-word')
    await upload(user, 'laporan.pdf', pdf_bytes(2), 'application/pdf')
    await user.should_see('2 pages')
    user.find(kind=ui.button, content='Convert to Word').click()
    await user.should_see('Download', retries=20)
    user.find('Download').click()
    resp = await user.download.next()
    text = '\n'.join(p.text for p in Document(io.BytesIO(resp.content)).paragraphs)
    assert 'Hal 1' in text and 'Hal 2' in text


async def test_resize_image_flow(user: User):
    buf = io.BytesIO()
    Image.new('RGB', (400, 200), 'red').save(buf, 'PNG')
    await user.open('/resize-image')
    await upload(user, 'foto.png', buf.getvalue(), 'image/png')
    await user.should_see('400 × 200 px', retries=10)
    user.find(kind=ui.number, content='Width').type('100')
    user.find(kind=ui.button, content='Resize images').click()
    await user.should_see('400 × 200 px → 100 × 50 px')
    user.find('Download').click()
    resp = await user.download.next()
    assert Image.open(io.BytesIO(resp.content)).size == (100, 50)


async def test_excel_to_csv_flow(user: User):
    from openpyxl import Workbook
    wb = Workbook()
    wb.active.title = 'Jan'
    wb.active.append(['a', 1.5])
    wb.create_sheet('Feb').append(['b', 2])
    buf = io.BytesIO()
    wb.save(buf)
    await user.open('/excel-to-csv')
    await upload(user, 'buku.xlsx', buf.getvalue(),
                 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
    await user.should_see('2 sheets')
    sep = next(t for t in user.find(ui.toggle).elements if 'semicolon' in t.options)
    sep.value = 'semicolon'
    user.find(kind=ui.button, content='Convert to CSV').click()
    await user.should_see('Download')
    user.find('Download').click()
    resp = await user.download.next()
    assert resp.content == 'a;1,5\r\n'.encode()
