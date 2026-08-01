from pathlib import Path

import pytest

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
        parse("report.docx", b"anything")


def test_empty_file_produces_no_pages():
    assert parse("empty.txt", b"   \n  ") == []


@pytest.mark.skipif(not LEASE_PDF.exists(), reason="demo PDF is not present")
def test_pdf_pages_are_numbered_from_one():
    pages = parse_pdf(Path(LEASE_PDF).read_bytes())

    assert [page.number for page in pages] == list(range(1, len(pages) + 1))
    assert any("security deposit" in page.text.lower() for page in pages)
