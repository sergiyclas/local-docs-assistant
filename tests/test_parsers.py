import io
from pathlib import Path

import pytest
from docx import Document

from app.ingest.parsers import UnsupportedFileError, parse, parse_pdf
from config import DEMO_DATA_DIR

LEASE_PDF = DEMO_DATA_DIR / "residential-lease-agreement.pdf"


def test_plain_text_becomes_one_page_without_a_number():
    pages = parse("notes.txt", b"Line one.\r\nLine two.")

    assert len(pages) == 1
    assert pages[0].number is None
    assert "Line one." in pages[0].text


def test_markdown_is_read_as_text():
    pages = parse("policy.md", b"# Title\n\nBody text.")

    assert "Body text." in pages[0].text


def test_unsupported_extension_is_rejected():
    with pytest.raises(UnsupportedFileError):
        parse("report.rtf", b"anything")


def docx_bytes(paragraphs: list[str], table: list[tuple[str, ...]] | None = None) -> bytes:
    document = Document()
    for paragraph in paragraphs:
        document.add_paragraph(paragraph)
    if table:
        created = document.add_table(rows=0, cols=len(table[0]))
        for row in table:
            for cell, value in zip(created.add_row().cells, row):
                cell.text = value

    buffer = io.BytesIO()
    document.save(buffer)
    return buffer.getvalue()


def test_word_paragraphs_are_read_as_one_page():
    pages = parse("policy.docx", docx_bytes(["Access is reviewed quarterly.", "Keys rotate yearly."]))

    assert len(pages) == 1
    assert pages[0].number is None
    assert "Access is reviewed quarterly." in pages[0].text
    assert "Keys rotate yearly." in pages[0].text


def test_word_tables_are_not_dropped():
    data = docx_bytes(["Certifications:"], table=[("Standard", "Audit"), ("ISO/IEC 27001", "March 2026")])
    text = parse("certs.docx", data)[0].text

    assert "ISO/IEC 27001 | March 2026" in text


def test_empty_word_document_produces_no_pages():
    assert parse("blank.docx", docx_bytes([" ", ""])) == []


def test_empty_file_produces_no_pages():
    assert parse("empty.txt", b"   \n  ") == []


@pytest.mark.skipif(not LEASE_PDF.exists(), reason="demo PDF is not present")
def test_pdf_pages_are_numbered_from_one():
    pages = parse_pdf(Path(LEASE_PDF).read_bytes())

    assert [page.number for page in pages] == list(range(1, len(pages) + 1))
    assert any("security deposit" in page.text.lower() for page in pages)
