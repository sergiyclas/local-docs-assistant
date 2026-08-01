import io
import re
from dataclasses import dataclass
from pathlib import Path

from pypdf import PdfReader


@dataclass
class Page:
    """A unit of text with an optional page number (PDFs have one, plain text does not)."""

    text: str
    number: int | None


class UnsupportedFileError(ValueError):
    pass


def _clean(text: str) -> str:
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def parse_pdf(data: bytes) -> list[Page]:
    reader = PdfReader(io.BytesIO(data))
    pages = []
    for index, page in enumerate(reader.pages, start=1):
        text = _clean(page.extract_text() or "")
        if text:
            pages.append(Page(text=text, number=index))
    return pages


def parse_text(data: bytes) -> list[Page]:
    text = _clean(data.decode("utf-8", errors="replace"))
    return [Page(text=text, number=None)] if text else []


def parse(filename: str, data: bytes) -> list[Page]:
    suffix = Path(filename).suffix.lower()
    if suffix == ".pdf":
        return parse_pdf(data)
    if suffix in {".md", ".txt"}:
        return parse_text(data)
    raise UnsupportedFileError(f"Unsupported file type: {suffix or filename}")
