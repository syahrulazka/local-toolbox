import pymupdf as fitz
import pytest

from modules.merge_pdf import core


def make_pdf(texts, password=None):
    doc = fitz.open()
    for t in texts:
        doc.new_page(width=200, height=300).insert_text((20, 50), t)
    kw = dict(encryption=fitz.PDF_ENCRYPT_AES_256, user_pw=password, owner_pw='o') if password else {}
    data = doc.tobytes(**kw)
    doc.close()
    return data


def page_texts(data):
    with fitz.open(stream=data, filetype='pdf') as doc:
        return [p.get_text().strip() for p in doc]


def test_merge_keeps_order_and_all_pages():
    out = core.merge([('a.pdf', make_pdf(['A1', 'A2'])), ('b.pdf', make_pdf(['B1'])),
                      ('c.pdf', make_pdf(['C1', 'C2', 'C3']))])
    assert page_texts(out) == ['A1', 'A2', 'B1', 'C1', 'C2', 'C3']


def test_same_file_twice():
    a = make_pdf(['A'])
    assert page_texts(core.merge([('a.pdf', a), ('a.pdf', a)])) == ['A', 'A']


def test_page_count():
    assert core.page_count(make_pdf(['1', '2', '3'])) == 3


def test_needs_two_files():
    with pytest.raises(core.MergeError, match='at least two'):
        core.merge([('a.pdf', make_pdf(['A']))])


def test_bad_and_locked_files_name_the_file():
    with pytest.raises(core.MergeError, match='broken.pdf: not a valid PDF'):
        core.merge([('a.pdf', make_pdf(['A'])), ('broken.pdf', b'not a pdf')])
    with pytest.raises(core.MergeError, match='locked.pdf: this PDF is password-protected'):
        core.page_count(make_pdf(['A'], password='x'), 'locked.pdf')
