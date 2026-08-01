from app.ingest.chunking import chunk_pages, split_text
from app.ingest.parsers import Page


def test_short_text_stays_one_chunk():
    assert split_text("A single short paragraph.") == ["A single short paragraph."]


def test_chunks_respect_the_size_limit():
    text = "\n\n".join(f"Paragraph number {index} with some filler words." for index in range(200))
    chunks = split_text(text, size=300, overlap=50)

    assert len(chunks) > 1
    assert all(len(chunk) <= 300 for chunk in chunks)


def test_paragraph_longer_than_the_limit_is_split():
    chunks = split_text("word " * 1000, size=200, overlap=20)

    assert len(chunks) > 1
    assert all(len(chunk) <= 200 for chunk in chunks)


def test_no_content_is_lost():
    text = "\n\n".join(f"Unique marker {index}." for index in range(50))
    joined = " ".join(split_text(text, size=200, overlap=30))

    assert all(f"Unique marker {index}." in joined for index in range(50))


def test_consecutive_chunks_overlap():
    text = "\n\n".join(f"Sentence {index} carries its own distinct payload of words." for index in range(40))
    chunks = split_text(text, size=250, overlap=60)

    assert any(chunks[index][-30:] in chunks[index + 1] for index in range(len(chunks) - 1))


def test_chunk_pages_keeps_the_page_number():
    chunks = chunk_pages([Page(text="Lease terms.", number=3), Page(text="Plain note.", number=None)])

    assert [chunk.page for chunk in chunks] == [3, None]
