import re
from dataclasses import dataclass

from app.ingest.parsers import Page
from config import CHUNK_OVERLAP, CHUNK_SIZE

_PARAGRAPH_SPLIT = re.compile(r"\n\s*\n")
_SENTENCE_SPLIT = re.compile(r"(?<=[.!?])\s+")


@dataclass
class Chunk:
    text: str
    page: int | None


def _split_long(text: str, size: int) -> list[str]:
    """Break a block that is longer than one chunk on sentence borders, then hard-cut."""
    parts: list[str] = []
    buffer = ""
    for sentence in _SENTENCE_SPLIT.split(text):
        while len(sentence) > size:
            parts.append(sentence[:size])
            sentence = sentence[size:]
        if not sentence:
            continue
        candidate = f"{buffer} {sentence}".strip()
        if len(candidate) <= size:
            buffer = candidate
        else:
            if buffer:
                parts.append(buffer)
            buffer = sentence
    if buffer:
        parts.append(buffer)
    return parts


def split_text(text: str, size: int = CHUNK_SIZE, overlap: int = CHUNK_OVERLAP) -> list[str]:
    """Group paragraphs into chunks of at most ``size`` characters with a trailing overlap."""
    blocks: list[str] = []
    for paragraph in _PARAGRAPH_SPLIT.split(text):
        paragraph = paragraph.strip()
        if not paragraph:
            continue
        blocks.extend(_split_long(paragraph, size) if len(paragraph) > size else [paragraph])

    chunks: list[str] = []
    buffer = ""
    for block in blocks:
        candidate = f"{buffer}\n\n{block}".strip()
        if len(candidate) <= size:
            buffer = candidate
            continue
        if buffer:
            chunks.append(buffer)
            tail = buffer[-overlap:].lstrip() if overlap else ""
            buffer = f"{tail}\n\n{block}".strip() if tail and len(tail) + len(block) <= size else block
        else:
            buffer = block
    if buffer:
        chunks.append(buffer)
    return chunks


def chunk_pages(pages: list[Page]) -> list[Chunk]:
    """Chunk every page separately so that each chunk keeps a single page reference."""
    return [Chunk(text=text, page=page.number) for page in pages for text in split_text(page.text)]
