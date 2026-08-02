import hashlib
from dataclasses import dataclass

import chromadb
from chromadb.config import Settings

from app.ingest.chunking import Chunk
from config import CHROMA_DIR, COLLECTION_NAME


@dataclass
class Retrieved:
    text: str
    filename: str
    page: int | None
    distance: float


@dataclass
class IndexedDocument:
    filename: str
    chunks: int
    pages: int


_client: chromadb.ClientAPI | None = None


def _get_client() -> chromadb.ClientAPI:
    global _client
    if _client is None:
        CHROMA_DIR.mkdir(parents=True, exist_ok=True)
        _client = chromadb.PersistentClient(path=str(CHROMA_DIR), settings=Settings(anonymized_telemetry=False))
    return _client


def _collection() -> chromadb.Collection:
    return _get_client().get_or_create_collection(name=COLLECTION_NAME, metadata={"hnsw:space": "cosine"})


def content_hash(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()[:16]


def is_indexed(file_hash: str) -> bool:
    return bool(_collection().get(where={"content_hash": file_hash}, limit=1)["ids"])


def add_document(filename: str, file_hash: str, chunks: list[Chunk], embeddings: list[list[float]]) -> int:
    """Store chunks with their file and page metadata. Ids are derived from the file hash,
    so re-adding the same content overwrites instead of duplicating."""
    metadatas = []
    for index, chunk in enumerate(chunks):
        metadata: dict[str, str | int] = {"filename": filename, "content_hash": file_hash, "chunk_index": index}
        if chunk.page is not None:
            metadata["page"] = chunk.page
        metadatas.append(metadata)

    _collection().upsert(
        ids=[f"{file_hash}:{index}" for index in range(len(chunks))],
        documents=[chunk.text for chunk in chunks],
        embeddings=embeddings,
        metadatas=metadatas,
    )
    return len(chunks)


def search(query_embedding: list[float], top_k: int) -> list[Retrieved]:
    result = _collection().query(
        query_embeddings=[query_embedding],
        n_results=top_k,
        include=["documents", "metadatas", "distances"],
    )
    if not result["ids"] or not result["ids"][0]:
        return []

    return [
        Retrieved(text=document, filename=metadata.get("filename", "unknown"), page=metadata.get("page"), distance=distance)
        for document, metadata, distance in zip(result["documents"][0], result["metadatas"][0], result["distances"][0])
    ]


def list_documents() -> list[IndexedDocument]:
    records = _collection().get(include=["metadatas"])
    by_file: dict[str, set[int]] = {}
    counts: dict[str, int] = {}
    for metadata in records["metadatas"]:
        filename = metadata.get("filename", "unknown")
        counts[filename] = counts.get(filename, 0) + 1
        pages = by_file.setdefault(filename, set())
        if (page := metadata.get("page")) is not None:
            pages.add(page)
    return [IndexedDocument(filename=name, chunks=counts[name], pages=len(by_file[name])) for name in sorted(counts)]


def delete_document(filename: str) -> int:
    """Remove every chunk of one document. Returns how many chunks were deleted."""
    collection = _collection()
    ids = collection.get(where={"filename": filename})["ids"]
    if ids:
        collection.delete(ids=ids)
    return len(ids)


def delete_all() -> None:
    _get_client().delete_collection(COLLECTION_NAME)
