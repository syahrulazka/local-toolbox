import io

import pymupdf as fitz
import pytest
from PIL import Image

from modules.image_to_pdf import core


def img_bytes(fmt, size=(120, 80), color=(255, 0, 0), mode='RGB', **save):
    im = Image.new(mode, size, color)
    buf = io.BytesIO()
    im.save(buf, fmt, **save)
    return buf.getvalue()


def marked_jpeg(orientation):
    """Landscape JPEG 200x100, red block in the top-left corner, with EXIF orientation."""
    im = Image.new('RGB', (200, 100), (255, 255, 255))
    im.paste((255, 0, 0), (0, 0, 50, 50))
    exif = Image.Exif()
    exif[0x0112] = orientation
    buf = io.BytesIO()
    im.save(buf, 'JPEG', quality=95, exif=exif)
    return buf.getvalue()


def render(pdf, page=0):
    with fitz.open(stream=pdf, filetype='pdf') as doc:
        pix = doc[page].get_pixmap(dpi=72)
        return Image.frombytes('RGB', (pix.width, pix.height), pix.samples)


def test_all_formats_one_page_each():
    files = [
        ('a.jpg', img_bytes('JPEG')),
        ('b.png', img_bytes('PNG')),
        ('c.webp', img_bytes('WEBP')),
        ('d.bmp', img_bytes('BMP')),
        ('e.gif', img_bytes('GIF')),
        ('f.tiff', img_bytes('TIFF')),
    ]
    pdf = core.images_to_pdf(files)
    with fitz.open(stream=pdf, filetype='pdf') as doc:
        assert doc.page_count == 6


def test_order_is_preserved():
    files = [('r.png', img_bytes('PNG', color=(255, 0, 0))),
             ('g.png', img_bytes('PNG', color=(0, 255, 0))),
             ('b.png', img_bytes('PNG', color=(0, 0, 255)))]
    pdf = core.images_to_pdf(files)
    colors = [render(pdf, i).getpixel((30, 30)) for i in range(3)]
    assert colors == [(255, 0, 0), (0, 255, 0), (0, 0, 255)]


def test_jpeg_embedded_without_recompression():
    jpg = img_bytes('JPEG', size=(300, 200), quality=77)
    pdf = core.images_to_pdf([('foto.jpg', jpg)])
    with fitz.open(stream=pdf, filetype='pdf') as doc:
        xref = doc[0].get_images()[0][0]
        info = doc.extract_image(xref)
        assert info['ext'] == 'jpeg'
        assert info['image'] == jpg


@pytest.mark.parametrize('orientation', [1, 3, 6, 8, 2, 5])
def test_exif_orientation(orientation):
    jpg = marked_jpeg(orientation)
    expected = Image.open(io.BytesIO(jpg))
    from PIL import ImageOps
    expected = ImageOps.exif_transpose(expected)
    pdf = core.images_to_pdf([('x.jpg', jpg)], page_size='original')
    got = render(pdf)
    exp = expected.resize(got.size)
    # Compare the four corner quadrants: red marker must be in the same corner.
    w, h = got.size
    for (x, y) in [(w // 8, h // 8), (w - w // 8, h // 8), (w // 8, h - h // 8), (w - w // 8, h - h // 8)]:
        g, e = got.getpixel((x, y)), exp.getpixel((x, y))
        assert (g[1] < 128) == (e[1] < 128), (orientation, (x, y), g, e)
    portrait = orientation in (5, 6, 7, 8)
    assert (got.height > got.width) == portrait


def test_transparency_becomes_white():
    im = Image.new('RGBA', (100, 100), (0, 0, 0, 0))
    im.paste((0, 0, 255, 255), (0, 0, 50, 100))
    buf = io.BytesIO()
    im.save(buf, 'PNG')
    pdf = core.images_to_pdf([('t.png', buf.getvalue())])
    page = render(pdf)
    w, h = page.size
    assert page.getpixel((w * 3 // 4, h // 2)) == (255, 255, 255)
    assert page.getpixel((w // 4, h // 2)) == (0, 0, 255)


def test_a4_orientation_and_margin():
    files = [('a.png', img_bytes('PNG', size=(400, 200)))]
    pdf = core.images_to_pdf(files, page_size='a4', orientation='landscape', margin_mm=20)
    with fitz.open(stream=pdf, filetype='pdf') as doc:
        page = doc[0]
        assert round(page.rect.width) == 842 and round(page.rect.height) == 595
        bbox = page.get_image_rects(page.get_images()[0][0])[0]
        margin = 20 * 72 / 25.4
        assert bbox.x0 >= margin - 0.5 and bbox.x1 <= page.rect.width - margin + 0.5
        assert bbox.y0 >= margin - 0.5 and bbox.y1 <= page.rect.height - margin + 0.5
    pdf = core.images_to_pdf(files, page_size='a4', orientation='portrait')
    with fitz.open(stream=pdf, filetype='pdf') as doc:
        assert round(doc[0].rect.width) == 595


def test_multipage_tiff():
    frames = [Image.new('RGB', (50, 50), c) for c in [(255, 0, 0), (0, 255, 0)]]
    buf = io.BytesIO()
    frames[0].save(buf, 'TIFF', save_all=True, append_images=frames[1:])
    pdf = core.images_to_pdf([('m.tif', buf.getvalue())])
    with fitz.open(stream=pdf, filetype='pdf') as doc:
        assert doc.page_count == 2


def test_errors():
    with pytest.raises(core.ImageError):
        core.images_to_pdf([])
    with pytest.raises(core.ImageError):
        core.images_to_pdf([('x.jpg', b'not an image')])
    with pytest.raises(core.ImageError):
        core.images_to_pdf([('a.png', img_bytes('PNG'))], page_size='a4', margin_mm=200)
