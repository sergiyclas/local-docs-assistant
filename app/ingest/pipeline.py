from dataclasses import dataclass
from pathlib import Path

from app.ingest.chunking import chunk_pages
from app.ingest.parsers import UnsupportedFileError, parse
from app.rag import store
from app.rag.embeddings import embed
from config import MAX_UPLOAD_BYTES, SUPPORTED_EXTENSIONS

_EMBED_BATCH = 32


@dataclass
class IngestResult:
    filename: str
    chunks: int
    pages: int
    already_indexed: bool


def ingest(filename: str, data: bytes) -> IngestResult:
    """Parse, chunk, embed and store one document. Re-uploading the same content is a no-op."""
    suffix = Path(filename).suffix.lower()
    if suffix not in SUPPORTED_EXTENSIONS:
        raise UnsupportedFileError(f"Unsupported file type: {suffix or filename}")
    if len(data) > MAX_UPLOAD_BYTES:
        raise ValueError(f"File is larger than {MAX_UPLOAD_BYTES // (1024 * 1024)} MB")

    file_hash = store.content_hash(data)
    if store.is_indexed(file_hash):
        return IngestResult(filename=filename, chunks=0, pages=0, already_indexed=True)

    pages = parse(filename, data)
    if not pages:
        raise ValueError("No readable text found in the file")

    chunks = chunk_pages(pages)
    embeddings: list[list[float]] = []
    for start in range(0, len(chunks), _EMBED_BATCH):
        embeddings.extend(embed([chunk.text for chunk in chunks[start : start + _EMBED_BATCH]]))

    store.add_document(filename, file_hash, chunks, embeddings)
    return IngestResult(filename=filename, chunks=len(chunks), pages=len(pages), already_indexed=False)
