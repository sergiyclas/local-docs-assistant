import math
import os
import re
import shutil
import tempfile
import zlib

_CHROMA_TMP = tempfile.mkdtemp(prefix="local-docs-assistant-tests-")
os.environ["CHROMA_DIR"] = _CHROMA_TMP
# The offline embedding below spreads distances differently from a real embedding model,
# so the relevance cut-off is relaxed for the test run. Unrelated text still lands at 1.0.
os.environ["MAX_DISTANCE"] = "0.85"

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

import main  # noqa: E402
from app import privacy  # noqa: E402
from app.llm.ollama import ChatResult  # noqa: E402
from app.rag import store  # noqa: E402

_DIMENSIONS = 512
_WORD = re.compile(r"[a-z0-9]+")


def fake_embed(texts: list[str], model: str | None = None) -> list[list[float]]:
    """A bag-of-words embedding: deterministic, offline, and close enough to real behaviour
    that relevant chunks land near the query and unrelated ones do not."""
    vectors = []
    for text in texts:
        vector = [0.0] * _DIMENSIONS
        for word in _WORD.findall(text.lower()):
            vector[zlib.crc32(word.encode()) % _DIMENSIONS] += 1.0
        norm = math.sqrt(sum(value * value for value in vector)) or 1.0
        vectors.append([value / norm for value in vector])
    return vectors


def fake_embed_one(text: str, model: str | None = None) -> list[float]:
    return fake_embed([text])[0]


@pytest.fixture(autouse=True)
def offline_ollama(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("app.ingest.pipeline.embed", fake_embed)
    monkeypatch.setattr("app.rag.retrieval.embed_one", fake_embed_one)
    monkeypatch.setattr(
        "app.api.routes.ollama.chat",
        lambda model, system, user, temperature=0.1: ChatResult(
            answer="Answer built from the provided context [1].",
            model=model,
            ttft_ms=10.0,
            total_ms=50.0,
            output_tokens=8,
        ),
    )
    monkeypatch.setattr("app.api.routes.ollama.list_models", lambda: ["llama3.2:3b", "mistral:7b-instruct-q4_K_M"])
    monkeypatch.setattr("main.ollama.is_available", lambda: True)


@pytest.fixture(autouse=True)
def clean_store():
    yield
    try:
        store.delete_all()
    except Exception:
        pass
    privacy.reset_stats()


@pytest.fixture
def client():
    with TestClient(main.app) as test_client:
        yield test_client


def pytest_sessionfinish(session, exitstatus):
    shutil.rmtree(_CHROMA_TMP, ignore_errors=True)
