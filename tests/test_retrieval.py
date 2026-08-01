from app.ingest.chunking import Chunk
from app.rag import store
from app.rag.retrieval import retrieve
from tests.conftest import fake_embed

CHUNKS = [
    Chunk(text="The notice period is sixty days.", page=1),
    Chunk(text="Backups are destroyed after thirty days.", page=2),
]


def index_sample():
    store.add_document("lease.txt", "hash-1", CHUNKS, fake_embed([chunk.text for chunk in CHUNKS]))


def test_matches_are_ordered_by_distance():
    index_sample()
    matches = retrieve("notice period", top_k=2, max_distance=1.0)

    assert matches[0].text == CHUNKS[0].text
    assert matches[0].distance <= matches[1].distance


def test_page_metadata_survives_the_round_trip():
    index_sample()
    matches = retrieve("notice period", top_k=1, max_distance=1.0)

    assert matches[0].page == 1
    assert matches[0].filename == "lease.txt"


def test_matches_beyond_the_cut_off_are_dropped():
    index_sample()

    assert retrieve("notice period", top_k=2, max_distance=0.01) == []


def test_top_k_limits_the_number_of_matches():
    index_sample()

    assert len(retrieve("days", top_k=1, max_distance=1.0)) == 1
