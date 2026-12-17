import io
import zipfile

import pytest
from openpyxl import load_workbook

from modules.csv_to_excel import core


def load(data):
    return load_workbook(io.BytesIO(data))


@pytest.mark.parametrize('raw,comma,expected', [
    ('007', False, '007'),
    ('081234567890', False, '081234567890'),
    ('3201234567890001', False, '3201234567890001'),   # NIK, 16 digits
    ('1234567890123456789', False, '1234567890123456789'),
    ('1.234,50', True, 1234.5),
    ('1.234,50', False, 1234.5),
    ('1.234.567', True, 1234567),
    ('1,234.50', False, 1234.5),
    ('1,234,567', False, 1234567),
    ('1234,5', True, 1234.5),
    ('1234.5', False, 1234.5),
    ('1.234', True, 1234),
    ('1.234', False, 1.234),
    ('-12', False, -12),
    ('0', False, 0),
    ('0,75', True, 0.75),
    ('42', False, 42),
    ('', False, None),
    ('abc', False, 'abc'),
    ('12a', False, '12a'),
    ('2024-01-05', False, '2024-01-05'),
])
def test_convert_value(raw, comma, expected):
    got = core.convert_value(raw, comma)
    assert got == expected and type(got) is type(expected)


def test_detect_semicolon_and_cp1252():
    data = 'nama;kode;harga\nCafé;007;1.234,50\nBudi;012;99,9\n'.encode('cp1252')
    p = core.parse_csv(data, 'x.csv')
    assert p.delimiter == ';' and p.encoding == 'cp1252'
    assert p.rows[1] == ['Café', '007', 1234.5]
    assert p.rows[2] == ['Budi', '012', 99.9]


def test_detect_comma_utf8_bom_and_quotes():
    data = '﻿nama,catatan,nilai\n"Ani","a, b; c",10\nBudi,"x",20\n'.encode('utf-8')
    p = core.parse_csv(data, 'x.csv')
    assert p.delimiter == ',' and p.encoding == 'utf-8-sig'
    assert p.rows[0][0] == 'nama'
    assert p.rows[1] == ['Ani', 'a, b; c', 10]


def test_single_file_xlsx_types_and_text_format():
    data = b'nik;hp;jumlah;rumus\n3201234567890001;08123456789;1.234,50;=1+1\n'
    res = core.convert([('data pelanggan.csv', data)])
    assert res.filename == 'data_pelanggan.xlsx'
    ws = load(res.data).active
    assert ws['A2'].value == '3201234567890001' and ws['A2'].data_type == 's'
    assert ws['A2'].number_format == '@'
    assert ws['B2'].value == '08123456789'
    assert ws['C2'].value == 1234.5
    assert ws['D2'].value == '=1+1' and ws['D2'].data_type == 's'


def test_multiple_files_one_workbook():
    files = [('a.csv', b'x,y\n1,2\n'), ('b.csv', b'p;q\n3;4\n'), ('a.csv', b'z\n5\n')]
    res = core.convert(files, mode='sheets')
    assert res.filename.endswith('.xlsx')
    wb = load(res.data)
    assert wb.sheetnames == ['a', 'b', 'a_2']
    assert wb['b']['A2'].value == 3


def test_multiple_files_zip():
    files = [('a.csv', b'x,y\n1,2\n'), ('b.csv', b'p;q\n3;4\n')]
    res = core.convert(files, mode='zip')
    with zipfile.ZipFile(io.BytesIO(res.data)) as zf:
        assert zf.namelist() == ['a.xlsx', 'b.xlsx']
        assert load(zf.read('b.xlsx')).active['B2'].value == 4


def test_sheet_title_sanitised():
    used = set()
    assert core.sheet_title('lap[1]:*?.csv', used) == 'lap_1'
    assert len(core.sheet_title('x' * 50 + '.csv', used)) == 31


def test_binary_rejected():
    with pytest.raises(core.CsvError):
        core.parse_csv(b'\x00\x01\x02binary', 'x.csv')
    with pytest.raises(core.CsvError):
        core.convert([])
