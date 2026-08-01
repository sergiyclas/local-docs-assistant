import httpx

from config import EMBEDDING_MODEL, OLLAMA_URL

_TIMEOUT = httpx.Timeout(120.0, connect=5.0)


class EmbeddingError(RuntimeError):
    pass


def embed(texts: list[str], model: str = EMBEDDING_MODEL) -> list[list[float]]:
    """Embed a batch of texts with the local Ollama embedding model."""
    if not texts:
        return []
    try:
        response = httpx.post(f"{OLLAMA_URL}/api/embed", json={"model": model, "input": texts}, timeout=_TIMEOUT)
        response.raise_for_status()
    except httpx.HTTPError as exc:
        raise EmbeddingError(f"Ollama embedding request failed: {exc}") from exc

    embeddings = response.json().get("embeddings")
    if not embeddings or len(embeddings) != len(texts):
        raise EmbeddingError("Ollama returned no embeddings for the given input")
    return embeddings


def embed_one(text: str, model: str = EMBEDDING_MODEL) -> list[float]:
    return embed([text], model=model)[0]
