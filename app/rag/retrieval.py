from app.rag import store
from app.rag.embeddings import embed_one
from app.rag.store import Retrieved
from config import MAX_DISTANCE, TOP_K


def retrieve(question: str, top_k: int = TOP_K, max_distance: float = MAX_DISTANCE) -> list[Retrieved]:
    """Embed the question locally and return the chunks close enough to be relevant."""
    matches = store.search(embed_one(question), top_k=top_k)
    return [match for match in matches if match.distance <= max_distance]
