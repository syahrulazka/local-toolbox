"""CSV -> Excel (pure logic, no UI). Uses only the csv module and openpyxl."""
from __future__ import annotations

import codecs
import csv
import io
import re
import zipfile
from dataclasses import dataclass

from openpyxl import Workbook
from openpyxl.cell.cell import ILLEGAL_CHARACTERS_RE
from openpyxl.utils import get_column_letter

from modules.common import MB, safe_stem

MAX_FILE_SIZE = 100 * MB
DELIMITERS = (',', ';', '\t', '|')
MAX_EXCEL_ROWS = 1_048_576


class CsvError(Exception):
    """User-facing error (message in English)."""


# ---------------------------------------------------------------- detection
def decode(data: bytes) -> tuple[str, str]:
    """Return (text, encoding name)."""
    if data.startswith(codecs.BOM_UTF8):
        return data[3:].decode('utf-8', errors='replace'), 'utf-8-sig'
    if data.startswith((codecs.BOM_UTF16_LE, codecs.BOM_UTF16_BE)):
        return data.decode('utf-16'), 'utf-16'
    try:
        return data.decode('utf-8'), 'utf-8'
    except UnicodeDecodeError:
        pass
    try:
        return data.decode('cp1252'), 'cp1252'
    except UnicodeDecodeError:
        return data.decode('latin-1'), 'latin-1'


def detect_delimiter(text: str) -> str:
    """Pick the delimiter that gives the most consistent multi-column rows."""
    sample_lines = [ln for ln in text.splitlines()[:50] if ln.strip()]
    if not sample_lines:
        return ','
    sample = '\n'.join(sample_lines)
    best, best_score = ',', (-1.0, 0)
    for d in DELIMITERS:
        counts = [len(r) for r in csv.reader(io.StringIO(sample), delimiter=d) if r]
        if not counts:
            continue
        common = max(set(counts), key=counts.count)
        if common < 2:
            continue
        consistency = counts.count(common) / len(counts)
        score = (consistency, common)
        if score > best_score:
            best, best_score = d, score
    return best


# ---------------------------------------------------------------- values
_INT = re.compile(r'[+-]?\d+')
_DOT_DEC = re.compile(r'[+-]?\d+\.\d+')
_COMMA_DEC = re.compile(r'[+-]?\d+,\d+')
_DOT_THOUS_COMMA_DEC = re.compile(r'[+-]?\d{1,3}(\.\d{3})+(,\d+)?')   # 1.234.567,89
_COMMA_THOUS_DOT_DEC = re.compile(r'[+-]?\d{1,3}(,\d{3})+(\.\d+)?')   # 1,234,567.89


def _digits_only(s: str) -> str:
    return re.sub(r'\D', '', s)


def convert_value(raw: str, decimal_comma: bool) -> str | int | float | None:
    """Turn a CSV cell into int/float where safe, else keep it as text.

    decimal_comma: file-level hint used only for ambiguous values like "1.234".
    """
    s = raw.strip()
    if s == '':
        return None
    unsigned = s.lstrip('+-')
    # Leading zeros (007, 0812...) and long digit strings (NIK, account no.) stay text.
    if len(unsigned) > 1 and unsigned[0] == '0' and unsigned[1].isdigit():
        return raw
    if len(_digits_only(unsigned)) > 15:
        return raw

    if _INT.fullmatch(s):
        return int(s)

    both_dot = _DOT_THOUS_COMMA_DEC.fullmatch(s)
    both_comma = _COMMA_THOUS_DOT_DEC.fullmatch(s)
    if _COMMA_DEC.fullmatch(s) and not both_comma:
        return _num(s.replace(',', '.'))                      # 1234,5
    if _DOT_DEC.fullmatch(s) and not both_dot:
        return _num(s)                                         # 1234.5
    if both_dot and (',' in s or decimal_comma):               # 1.234,50 / 1.234
        return _num(s.replace('.', '').replace(',', '.'))
    if both_comma and ('.' in s or not decimal_comma):         # 1,234.50 / 1,234
        return _num(s.replace(',', ''))
    if both_dot:                                               # 1.234 with dot-decimal file
        return _num(s)
    if both_comma:                                             # 1,234 with comma-decimal file
        return _num(s.replace(',', '.'))
    return raw


def _num(s: str) -> int | float:
    f = float(s)
    return int(f) if f.is_integer() and '.' not in s else f


# ---------------------------------------------------------------- parsing
@dataclass
class ParsedCsv:
    name: str
    rows: list[list]
    delimiter: str
    encoding: str


def parse_csv(data: bytes, name: str = 'data.csv') -> ParsedCsv:
    if len(data) > MAX_FILE_SIZE:
        raise CsvError(f'{name}: file is larger than 100 MB.')
    if b'\x00' in data[:4096] and not data.startswith((codecs.BOM_UTF16_LE, codecs.BOM_UTF16_BE)):
        raise CsvError(f'{name}: this is not a CSV text file.')
    text, enc = decode(data)
    delim = detect_delimiter(text)
    decimal_comma = delim == ';'
    rows = []
    for raw_row in csv.reader(io.StringIO(text, newline=''), delimiter=delim):
        rows.append([convert_value(c, decimal_comma) for c in raw_row])
        if len(rows) > MAX_EXCEL_ROWS:
            raise CsvError(f'{name}: more than {MAX_EXCEL_ROWS:,} rows, which is over the Excel limit.')
    return ParsedCsv(name, rows, delim, enc)


# ---------------------------------------------------------------- writing
_BAD_SHEET_CHARS = re.compile(r'[\[\]:*?/\\]')


def sheet_title(name: str, used: set[str]) -> str:
    base = _BAD_SHEET_CHARS.sub('_', safe_stem(name, 'Sheet'))[:31] or 'Sheet'
    title, n = base, 2
    while title.lower() in used:
        suffix = f'_{n}'
        title = base[:31 - len(suffix)] + suffix
        n += 1
    used.add(title.lower())
    return title


def _fill_sheet(ws, rows: list[list]) -> None:
    widths: dict[int, int] = {}
    for r, row in enumerate(rows, start=1):
        for c, value in enumerate(row, start=1):
            if value is None:
                continue
            if isinstance(value, str):
                value = ILLEGAL_CHARACTERS_RE.sub('', value)
            cell = ws.cell(row=r, column=c, value=value)
            if isinstance(value, str):
                cell.data_type = 's'          # never a formula (e.g. "=1+1")
                cell.number_format = '@'      # stays text when edited in Excel
            widths[c] = max(widths.get(c, 0), len(str(value)))
    for c, w in widths.items():
        ws.column_dimensions[get_column_letter(c)].width = min(max(w + 2, 8), 60)


def _workbook_bytes(sheets: list[ParsedCsv]) -> bytes:
    wb = Workbook()
    wb.remove(wb.active)
    used: set[str] = set()
    for p in sheets:
        ws = wb.create_sheet(sheet_title(p.name, used))
        _fill_sheet(ws, p.rows)
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


XLSX_MIME = 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'


@dataclass
class Result:
    filename: str
    data: bytes
    mime: str


def convert(files: list[tuple[str, bytes]], mode: str = 'sheets') -> Result:
    """mode='sheets': one .xlsx, one sheet per CSV. mode='zip': a .zip of separate .xlsx files."""
    if not files:
        raise CsvError('Add at least one CSV file.')
    parsed = [parse_csv(data, name) for name, data in files]
    if len(parsed) == 1:
        return Result(f'{safe_stem(parsed[0].name, "data")}.xlsx', _workbook_bytes(parsed), XLSX_MIME)
    if mode == 'zip':
        buf = io.BytesIO()
        used: set[str] = set()
        with zipfile.ZipFile(buf, 'w', zipfile.ZIP_DEFLATED) as zf:
            for p in parsed:
                stem = safe_stem(p.name, 'data')
                fname, n = f'{stem}.xlsx', 2
                while fname in used:
                    fname, n = f'{stem}_{n}.xlsx', n + 1
                used.add(fname)
                zf.writestr(fname, _workbook_bytes([p]))
        return Result('csv_to_excel.zip', buf.getvalue(), 'application/zip')
    if mode != 'sheets':
        raise CsvError('Unknown output mode.')
    return Result('csv_to_excel.xlsx', _workbook_bytes(parsed), XLSX_MIME)
