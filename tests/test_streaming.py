import json

import pytest

from app.llm.ollama import OllamaError, StreamChunk
from app.rag.prompt import NOT_FOUND_ANSWER

LEASE_NOTE = b"The notice period is sixty days."


def upload(client, name: str = "lease.txt", data: bytes = LEASE_NOTE):
    return client.post("/api/documents", files={"file": (name, data, "text/plain")})


def parse_events(text: str) -> list[tuple[str, dict]]:
    events = []
    for block in text.strip().split("\n\n"):
        name, data = "", ""
        for line in block.split("\n"):
            if line.startswith("event: "):
                name = line[7:]
            elif line.startswith("data: "):
                data += line[6:]
        events.append((name, json.loads(data)))
    return events


def stream(client, question: str, model: str | None = None) -> list[tuple[str, dict]]:
    response = client.post("/api/ask/stream", json={"question": question, "model": model})
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/event-stream")
    return parse_events(response.text)


@pytest.fixture
def streaming_model(monkeypatch):
    def fake_stream(model, system, user, temperature=0.1):
        for word in ["Sixty ", "days ", "of ", "notice. ", "[1]"]:
            yield StreamChunk(text=word, done=False)
        yield StreamChunk(text="", done=True, output_tokens=5)

    monkeypatch.setattr("app.api.routes.ollama.stream_chat", fake_stream)


def test_tokens_arrive_one_event_at_a_time(client, streaming_model):
    upload(client)
    events = stream(client, "notice period")

    tokens = [data["text"] for name, data in events if name == "token"]
    assert len(tokens) == 5
    assert "".join(tokens) == "Sixty days of notice. [1]"


def test_sources_are_sent_in_the_final_event(client, streaming_model):
    upload(client)
    events = stream(client, "notice period")

    name, data = events[-1]
    assert name == "done"
    assert data["sources"][0]["filename"] == "lease.txt"
    assert data["model"] == "llama3.2:3b"
    assert data["elapsed_ms"] > 0


def test_question_outside_the_documents_streams_a_refusal_without_sources(client, streaming_model):
    upload(client)
    events = stream(client, "quantum entanglement supernova")

    assert [data["text"] for name, data in events if name == "token"] == [NOT_FOUND_ANSWER]
    assert events[-1][1]["sources"] == []


def test_a_model_refusal_drops_the_sources(client, monkeypatch):
    upload(client)
    monkeypatch.setattr(
        "app.api.routes.ollama.stream_chat",
        lambda model, system, user, temperature=0.1: iter(
            [StreamChunk(text=NOT_FOUND_ANSWER, done=False), StreamChunk(text="", done=True, output_tokens=7)]
        ),
    )
    events = stream(client, "notice period")

    assert events[-1][1]["sources"] == []


def test_a_failure_mid_stream_becomes_an_error_event(client, monkeypatch):
    upload(client)

    def failing_stream(model, system, user, temperature=0.1):
        yield StreamChunk(text="Sixty ", done=False)
        raise OllamaError("model not found")

    monkeypatch.setattr("app.api.routes.ollama.stream_chat", failing_stream)
    events = stream(client, "notice period")

    assert [data["text"] for name, data in events if name == "token"] == ["Sixty "]
    assert events[-1][0] == "error"
    assert "model not found" in events[-1][1]["detail"]


def test_the_selected_model_is_streamed_back(client, streaming_model):
    upload(client)
    events = stream(client, "notice period", model="mistral:7b-instruct-q4_K_M")

    assert events[-1][1]["model"] == "mistral:7b-instruct-q4_K_M"
