"""Excel -> CSV (pure logic, no UI). Uses openpyxl and the csv module.

Values are written as stored in the workbook, not as Excel displays them: formulas give
their last calculated result, dates become YYYY-MM-DD (with HH:MM:SS when there is a time),
numbers keep their full precision and never use scientific notation. With a semicolon
separator the decimal mark becomes a comma (1234,5), the usual European/Indonesian style,
which is also what CSV to Excel expects when it reads the file back.
"""
from __future__ import annotations

import csv
import datetime as dt
import io
import zipfile
from dataclasses import dataclass
from decimal import Decimal

from openpyxl import load_workbook
from openpyxl.utils.exceptions import InvalidFileException

from modules.common import MB, safe_stem

MAX_FILE_SIZE = 100 * MB
SEPARATORS = {'comma': ',', 'semicolon': ';', 'tab': '\t'}
ALL_SHEETS = '__all__'
CSV_MIME = 'text/csv'
_OLE_MAGIC = b'\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1'   # old .xls, and every password-protected workbook


class ExcelError(Exception):
    """User-facing error (message in English)."""


@dataclass
class Result:
    filename: str
    data: bytes
    mime: str
    sheets: int
    rows: int


def _open(data: bytes, name: str):
    if len(data) > MAX_FILE_SIZE:
        raise ExcelError(f'{name}: file is larger than 100 MB.')
    if data.startswith(_OLE_MAGIC):
        raise ExcelError(f'{name}: this is an old .xls file or a password-protected workbook. '
                         'Open it in Excel and save it as .xlsx without a password.')
    try:
        return load_workbook(io.BytesIO(data), read_only=True, data_only=True)
    except (zipfile.BadZipFile, InvalidFileException, KeyError, OSError, ValueError) as exc:
        raise ExcelError(f'{name}: not a valid Excel file (.xlsx), or the file is damaged.') from exc


def sheet_names(data: bytes, name: str) -> list[str]:
    """Worksheet names in workbook order (chart sheets are left out)."""
    wb = _open(data, name)
    try:
        names = [ws.title for ws in wb.worksheets]
    finally:
        wb.close()
    if not names:
        raise ExcelError(f'{name}: this workbook has no worksheets.')
    return names


def format_value(v, decimal_comma: bool = False) -> str:
    if v is None:
        return ''
    if isinstance(v, bool):
        return 'TRUE' if v else 'FALSE'
    if isinstance(v, int):
        return str(v)
    if isinstance(v, float):
        if v.is_integer() and abs(v) < 1e15:
            return str(int(v))
        s = format(Decimal(repr(v)), 'f')
        return s.replace('.', ',') if decimal_comma else s
    if isinstance(v, dt.datetime):
        if v.time() == dt.time(0):
            return v.date().isoformat()
        return v.replace(microsecond=0).isoformat(sep=' ')
    if isinstance(v, dt.time):
        return v.replace(microsecond=0).isoformat()
    if isinstance(v, dt.date):
        return v.isoformat()
    if isinstance(v, dt.timedelta):
        total = int(v.total_seconds())
        sign, total = ('-', -total) if total < 0 else ('', total)
        return f'{sign}{total // 3600}:{total % 3600 // 60:02d}:{total % 60:02d}'
    return str(v)


def _sheet_rows(ws, decimal_comma: bool) -> list[list[str]]:
    ws.reset_dimensions()  # some writers store a wrong size; read what is really there
    rows: list[list[str]] = []
    for raw in ws.iter_rows(values_only=True):
        row = [format_value(v, decimal_comma) for v in raw]
        while row and row[-1] == '':
            row.pop()
        rows.append(row)
    while rows and not rows[-1]:
        rows.pop()
    width = max((len(r) for r in rows), default=0)
    return [r + [''] * (width - len(r)) for r in rows]


def _csv_bytes(rows: list[list[str]], delimiter: str, bom: bool) -> bytes:
    buf = io.StringIO(newline='')
    csv.writer(buf, delimiter=delimiter).writerows(rows)  # RFC 4180: CRLF, quotes when needed
    return buf.getvalue().encode('utf-8-sig' if bom else 'utf-8')


def convert(data: bytes, name: str, sheet: str = ALL_SHEETS, separator: str = 'comma',
            bom: bool = False) -> Result:
    """One sheet -> a .csv file. All sheets -> one .csv if there is only one, else a .zip."""
    if separator not in SEPARATORS:
        raise ExcelError('Unknown separator.')
    delimiter = SEPARATORS[separator]
    stem = safe_stem(name, 'workbook')
    wb = _open(data, name)
    try:
        titles = [ws.title for ws in wb.worksheets]
        if sheet != ALL_SHEETS and sheet not in titles:
            raise ExcelError(f'{name}: there is no sheet called "{sheet}".')
        chosen = titles if sheet == ALL_SHEETS else [sheet]
        tables = [(t, _sheet_rows(wb[t], delimiter == ';')) for t in chosen]
    finally:
        wb.close()

    tables = [(t, rows) for t, rows in tables if rows]
    if not tables:
        raise ExcelError(f'{name}: the selected sheet is empty.' if sheet != ALL_SHEETS
                         else f'{name}: every sheet in this workbook is empty.')
    total_rows = sum(len(rows) for _, rows in tables)

    if len(tables) == 1:
        title, rows = tables[0]
        filename = f'{stem}.csv' if len(titles) == 1 else f'{stem}_{safe_stem(title, "sheet")}.csv'
        return Result(filename, _csv_bytes(rows, delimiter, bom), CSV_MIME, 1, total_rows)

    buf = io.BytesIO()
    used: set[str] = set()
    with zipfile.ZipFile(buf, 'w', zipfile.ZIP_DEFLATED) as zf:
        for title, rows in tables:
            base = safe_stem(title, 'sheet')
            fname, n = f'{base}.csv', 2
            while fname.lower() in used:
                fname, n = f'{base}_{n}.csv', n + 1
            used.add(fname.lower())
            zf.writestr(fname, _csv_bytes(rows, delimiter, bom))
    return Result(f'{stem}_csv.zip', buf.getvalue(), 'application/zip', len(tables), total_rows)
