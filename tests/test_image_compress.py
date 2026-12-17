import io
import random
import zipfile

import pytest
from PIL import Image

from modules.image_compress import core


def photo(size=(800, 600), fmt='JPEG', mode='RGB', **save):
    """Noisy, photo-like image so compression has something to do."""
    rnd = random.Random(1)
    im = Image.new(mode, size)
    px = im.load()
    for y in range(0, size[1]):
        for x in range(0, size[0]):
            base = ((x * 255) // size[0], (y * 255) // size[1], 128)
            noise = rnd.randint(-20, 20)
            c = tuple(max(0, min(255, v + noise)) for v in base)
            px[x, y] = c + ((255,) if mode == 'RGBA' else ())
    buf = io.BytesIO()
    im.save(buf, fmt, **save)
    return buf.getvalue()


@pytest.fixture(scope='module')
def jpg_hq():
    return photo(quality=98)


@pytest.fixture(scope='module')
def png_photo():
    return photo(fmt='PNG')


def test_jpeg_gets_smaller_and_levels_are_ordered(jpg_hq):
    sizes = {lvl: len(core.compress(jpg_hq, 'foto.jpg', lvl).data) for lvl in core.LEVELS}
    assert sizes['ekstrem'] < sizes['rekomendasi'] < sizes['ringan'] < len(jpg_hq)
    r = core.compress(jpg_hq, 'foto.jpg')
    assert r.filename == 'foto_compressed.jpg' and r.mime == 'image/jpeg'
    assert Image.open(io.BytesIO(r.data)).format == 'JPEG'
    assert r.saved_pct > 0


def test_png_quantised_and_keeps_alpha():
    im = Image.open(io.BytesIO(photo((300, 200), fmt='PNG'))).convert('RGBA')
    im.paste((0, 0, 0, 0), (0, 100, 300, 200))           # bottom half fully transparent
    buf = io.BytesIO()
    im.save(buf, 'PNG')
    r = core.compress(buf.getvalue(), 'logo.png', 'rekomendasi')
    out = Image.open(io.BytesIO(r.data))
    assert out.format == 'PNG' and len(r.data) < len(buf.getvalue())
    assert out.convert('RGBA').getpixel((10, 150))[3] == 0      # transparent stays transparent
    assert out.convert('RGBA').getpixel((10, 10))[3] == 255


def test_never_larger_than_original():
    low = photo((200, 150), quality=35)   # already heavily compressed
    r = core.compress(low, 'kecil.jpg', 'ringan')
    assert r.kept_original and r.data == low and r.saved_pct == 0


def test_resize_max_side(jpg_hq):
    r = core.compress(jpg_hq, 'foto.jpg', max_side=400)
    assert (r.width, r.height) == (400, 300)
    assert Image.open(io.BytesIO(r.data)).size == (400, 300)


def test_convert_to_webp_and_jpg_flattens_alpha():
    buf = io.BytesIO()
    Image.new('RGBA', (50, 50), (255, 0, 0, 0)).save(buf, 'PNG')
    r = core.compress(buf.getvalue(), 'a.png', fmt='jpg')
    assert r.filename == 'a_compressed.jpg'
    assert Image.open(io.BytesIO(r.data)).getpixel((25, 25))[0] > 240  # white, not black
    r = core.compress(buf.getvalue(), 'a.png', fmt='webp')
    assert Image.open(io.BytesIO(r.data)).format == 'WEBP' and r.mime == 'image/webp'


def test_exif_rotation_baked_in():
    im = Image.new('RGB', (200, 100), (0, 128, 255))
    exif = Image.Exif()
    exif[0x0112] = 6
    buf = io.BytesIO()
    im.save(buf, 'JPEG', exif=exif, quality=95)
    r = core.compress(buf.getvalue(), 'hp.jpg', 'ekstrem')
    out = Image.open(io.BytesIO(r.data))
    assert out.size == (100, 200)
    assert out.getexif().get(0x0112) in (None, 1)


@pytest.mark.parametrize('fmt', ['BMP', 'TIFF', 'GIF'])
def test_other_inputs_become_png(fmt):
    buf = io.BytesIO()
    Image.new('RGB', (64, 64), (10, 200, 30)).save(buf, fmt)
    r = core.compress(buf.getvalue(), f'x.{fmt.lower()}')
    assert r.filename == 'x_compressed.png'


def test_bundle(jpg_hq, png_photo):
    results = [core.compress(jpg_hq, 'a.jpg'), core.compress(png_photo, 'b.png'),
               core.compress(jpg_hq, 'a.jpg')]
    name, data, mime = core.bundle(results)
    assert name == 'compressed_images.zip' and mime == 'application/zip'
    with zipfile.ZipFile(io.BytesIO(data)) as zf:
        assert zf.namelist() == ['a_compressed.jpg', 'b_compressed.png', 'a_compressed_2.jpg']
    assert core.bundle(results[:1])[0] == 'a_compressed.jpg'


def test_errors():
    with pytest.raises(core.CompressError):
        core.compress(b'bukan gambar', 'x.jpg')
    with pytest.raises(core.CompressError):
        core.compress(photo((20, 20)), 'x.jpg', level='super')
    with pytest.raises(core.CompressError):
        core.bundle([])
