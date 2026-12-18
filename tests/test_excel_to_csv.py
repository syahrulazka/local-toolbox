import datetime as dt
import io
import zipfile

import pytest
from openpyxl import Workbook

from modules.excel_to_csv import core


def xlsx(sheets: dict[str, list[list]]) -> bytes:
    wb = Workbook()
    wb.remove(wb.active)
    for title, rows in sheets.items():
        ws = wb.create_sheet(title)
        for row in rows:
            ws.append(row)
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


ONE = xlsx({'Data': [['Nama', 'Telepon', 'Harga', 'Tanggal'],
                     ['Budi, S.T.', '0812345', 1234.5, dt.datetime(2026, 3, 1)],
                     ['Ani "A"', '0899', 10.0, dt.datetime(2026, 3, 1, 14, 30)]]})


def text(r, enc='utf-8'):
    return r.data.decode(enc)


def test_single_sheet_comma():
    r = core.convert(ONE, 'laporan.xlsx')
    assert r.filename == 'laporan.csv' and r.mime == 'text/csv' and r.rows == 3 and r.sheets == 1
    assert text(r).split('\r\n') == [
        'Nama,Telepon,Harga,Tanggal',
        '"Budi, S.T.",0812345,1234.5,2026-03-01',
        '"Ani ""A""",0899,10,2026-03-01 14:30:00',
        '']


def test_semicolon_uses_decimal_comma():
    r = core.convert(ONE, 'laporan.xlsx', separator='semicolon')
    assert 'Budi, S.T.;0812345;1234,5;2026-03-01' in text(r)  # comma needs no quotes here


def test_tab_and_bom():
    r = core.convert(ONE, 'laporan.xlsx', separator='tab', bom=True)
    assert r.data.startswith(b'\xef\xbb\xbf')
    assert text(r, 'utf-8-sig').startswith('Nama\tTelepon\tHarga\tTanggal\r\n')


@pytest.mark.parametrize('value, comma, expected', [
    (None, False, ''), (True, False, 'TRUE'), (7, False, '7'), (3.0, False, '3'),
    (0.1, False, '0.1'), (1e-05, False, '0.00001'), (2.5, True, '2,5'),
    (dt.date(2026, 1, 2), False, '2026-01-02'), (dt.time(8, 5, 0, 900), False, '08:05:00'),
    (dt.timedelta(hours=26, minutes=3), False, '26:03:00'), ('ünï', False, 'ünï'),
])
def test_format_value(value, comma, expected):
    assert core.format_value(value, comma) == expected


def test_trailing_blanks_trimmed_and_rows_padded():
    data = xlsx({'S': [['a', 'b', 'c'], ['x'], [None, None], []]})
    assert text(core.convert(data, 'x.xlsx')) == 'a,b,c\r\nx,,\r\n'


def test_sheets_all_and_one():
    data = xlsx({'Jan 2026': [['a', 1]], 'Kosong': [], 'Feb': [['b', 2]]})
    assert core.sheet_names(data, 'x.xlsx') == ['Jan 2026', 'Kosong', 'Feb']
    r = core.convert(data, 'buku.xlsx')
    assert r.filename == 'buku_csv.zip' and r.sheets == 2 and r.rows == 2
    zf = zipfile.ZipFile(io.BytesIO(r.data))
    assert zf.namelist() == ['Jan_2026.csv', 'Feb.csv']           # empty sheet skipped
    assert zf.read('Feb.csv') == b'b,2\r\n'
    one = core.convert(data, 'buku.xlsx', sheet='Feb')
    assert one.filename == 'buku_Feb.csv' and one.data == b'b,2\r\n'


def test_formula_result_is_used():
    wb = Workbook()
    wb.active.append([1, 2, '=A1+B1'])
    buf = io.BytesIO()
    wb.save(buf)
    # openpyxl does not calculate, so there is no cached result: the cell is empty, not "=A1+B1"
    assert text(core.convert(buf.getvalue(), 'f.xlsx')) == '1,2\r\n'


@pytest.mark.parametrize('data, kwargs, msg', [
    (b'not excel', {}, 'not a valid Excel file'),
    (b'\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1' + b'\0' * 100, {}, 'old .xls file or a password-protected'),
    (xlsx({'A': []}), {}, 'every sheet in this workbook is empty'),
    (xlsx({'A': [], 'B': [[1]]}), {'sheet': 'A'}, 'selected sheet is empty'),
    (ONE, {'sheet': 'Nope'}, 'no sheet called'),
    (ONE, {'separator': 'pipe'}, 'Unknown separator'),
])
def test_errors(data, kwargs, msg):
    with pytest.raises(core.ExcelError, match=msg):
        core.convert(data, 'x.xlsx', **kwargs)
