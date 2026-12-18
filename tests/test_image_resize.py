import io
import zipfile

import pytest
from PIL import Image

from modules.image_resize import core


def img_bytes(size=(400, 200), fmt='PNG', mode='RGB', exif_orientation=None):
    im = Image.new(mode, size, (200, 30, 30) if mode == 'RGB' else (200, 30, 30, 128))
    buf = io.BytesIO()
    kw = {}
    if exif_orientation:
        exif = Image.Exif()
        exif[0x0112] = exif_orientation
        kw['exif'] = exif.tobytes()
    im.save(buf, fmt, **kw)
    return buf.getvalue()


def opened(r):
    return Image.open(io.BytesIO(r.data))


@pytest.mark.parametrize('kw, expected', [
    ({'percent': 50}, (200, 100)),
    ({'percent': 200}, (800, 400)),
    ({'width': 100}, (100, 50)),
    ({'height': 50}, (100, 50)),
    ({'width': 100, 'height': 100}, (100, 50)),            # fits inside the box
    ({'width': 100, 'height': 100, 'keep_ratio': False}, (100, 100)),
    ({'width': 100, 'keep_ratio': False}, (100, 200)),     # empty side keeps its length
])
def test_target_size(kw, expected):
    assert core.target_size((400, 200), **kw) == expected


@pytest.mark.parametrize('kw, msg', [
    ({}, 'Enter a width'),
    ({'percent': 0}, 'between 1 and 400'),
    ({'percent': 500}, 'between 1 and 400'),
    ({'width': 0, 'height': 10}, 'at least 1 pixel'),
    ({'width': 30_000}, 'too large'),
])
def test_target_size_errors(kw, msg):
    with pytest.raises(core.ResizeError, match=msg):
        core.target_size((400, 200), **kw)


def test_tiny_result_is_at_least_one_pixel():
    assert core.target_size((1000, 2), percent=10) == (100, 1)


@pytest.mark.parametrize('fmt, ext, mime', [('PNG', 'png', 'image/png'), ('JPEG', 'jpg', 'image/jpeg'),
                                            ('WEBP', 'webp', 'image/webp'), ('BMP', 'png', 'image/png')])
def test_keeps_format(fmt, ext, mime):
    r = core.resize(img_bytes(fmt=fmt), f'foto.{fmt.lower()}', width=100)
    assert r.filename == f'foto_resized.{ext}' and r.mime == mime
    assert opened(r).size == (100, 50) and r.old_size == (400, 200) and r.new_size == (100, 50)


def test_transparency_kept_in_png():
    r = core.resize(img_bytes(mode='RGBA'), 'logo.png', percent=50)
    assert opened(r).mode == 'RGBA'


def test_exif_rotation_is_applied_first():
    r = core.resize(img_bytes((400, 200), 'JPEG', exif_orientation=6), 'hp.jpg', width=100)
    assert r.old_size == (200, 400) and opened(r).size == (100, 200)


def test_bad_file():
    with pytest.raises(core.ResizeError, match='not a supported image'):
        core.resize(b'not an image', 'x.png', percent=50)


def test_bundle():
    a = core.resize(img_bytes(), 'a.png', percent=50)
    b = core.resize(img_bytes(), 'a.png', percent=25)
    name, data, mime = core.bundle([a, b])
    assert name == 'resized_images.zip' and mime == 'application/zip'
    assert sorted(zipfile.ZipFile(io.BytesIO(data)).namelist()) == ['a_resized.png', 'a_resized_2.png']
    assert core.bundle([a])[0] == 'a_resized.png'
    with pytest.raises(core.ResizeError):
        core.bundle([])
