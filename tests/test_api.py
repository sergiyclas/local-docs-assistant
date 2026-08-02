from app.llm.ollama import ChatResult
from app.rag.prompt import NOT_FOUND_ANSWER

DOCX_MIME = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"

LEASE_NOTE = (
    "The notice period is sixty days.\n\n"
    "The security deposit equals two months rent.\n\n"
    "Pets are allowed for a fee of three hundred dollars."
).encode()


def upload(client, name: str = "lease.txt", data: bytes = LEASE_NOTE):
    return client.post("/api/documents", files={"file": (name, data, "text/plain")})


def test_health_reports_version_and_ollama_status(client):
    body = client.get("/health").json()

    assert body["status"] == "ok"
    assert body["ollama"] == "connected"
    assert body["version"]


def test_upload_indexes_the_document(client):
    response = upload(client)

    assert response.status_code == 200
    assert response.json()["chunks"] > 0
    assert response.json()["already_indexed"] is False
    assert [document["filename"] for document in client.get("/api/documents").json()] == ["lease.txt"]


def test_uploading_the_same_content_twice_does_not_duplicate_chunks(client):
    first = upload(client).json()
    second = upload(client).json()

    assert second["already_indexed"] is True
    documents = client.get("/api/documents").json()
    assert len(documents) == 1
    assert documents[0]["chunks"] == first["chunks"]


def test_unsupported_file_type_is_rejected(client):
    response = client.post("/api/documents", files={"file": ("report.rtf", b"body", "application/octet-stream")})

    assert response.status_code == 415


def test_word_documents_are_accepted(client):
    from tests.test_parsers import docx_bytes

    data = docx_bytes(["The notice period is sixty days."])
    response = client.post("/api/documents", files={"file": ("lease.docx", data, DOCX_MIME)})

    assert response.status_code == 200
    assert response.json()["chunks"] == 1


def test_empty_file_is_rejected(client):
    response = client.post("/api/documents", files={"file": ("empty.txt", b"", "text/plain")})

    assert response.status_code == 400


def test_answer_carries_the_sources_it_was_built_from(client):
    upload(client)
    body = client.post("/api/ask", json={"question": "notice period"}).json()

    assert body["sources"]
    assert body["sources"][0]["filename"] == "lease.txt"
    assert body["sources"][0]["snippet"]
    assert body["model"] == "llama3.2:3b"


def test_question_outside_the_documents_is_refused_without_calling_the_model(client):
    upload(client)
    body = client.post("/api/ask", json={"question": "quantum entanglement supernova"}).json()

    assert body["answer"] == NOT_FOUND_ANSWER
    assert body["sources"] == []


def test_a_model_refusal_is_returned_without_sources(client, monkeypatch):
    upload(client)
    monkeypatch.setattr(
        "app.api.routes.ollama.chat",
        lambda model, system, user, temperature=0.1: ChatResult(
            answer=NOT_FOUND_ANSWER, model=model, ttft_ms=1.0, total_ms=2.0, output_tokens=3
        ),
    )
    body = client.post("/api/ask", json={"question": "notice period"}).json()

    assert body["answer"] == NOT_FOUND_ANSWER
    assert body["sources"] == []


def test_asking_with_an_empty_library_is_refused(client):
    body = client.post("/api/ask", json={"question": "notice period"}).json()

    assert body["answer"] == NOT_FOUND_ANSWER


def test_empty_question_is_rejected(client):
    assert client.post("/api/ask", json={"question": ""}).status_code == 422


def test_selected_model_is_used_for_the_answer(client):
    upload(client)
    body = client.post("/api/ask", json={"question": "notice period", "model": "mistral:7b-instruct-q4_K_M"}).json()

    assert body["model"] == "mistral:7b-instruct-q4_K_M"


def test_model_list_marks_the_configured_default(client):
    body = client.get("/api/models").json()

    assert "llama3.2:3b" in body["models"]
    assert body["default"] == "llama3.2:3b"


def test_privacy_counter_stays_at_zero_during_normal_use(client):
    upload(client)
    client.post("/api/ask", json={"question": "notice period"})
    body = client.get("/api/privacy").json()

    assert body["external_requests"] == 0
    assert body["external_hosts"] == []


def test_deleting_one_document_keeps_the_others(client):
    upload(client, "lease.txt")
    upload(client, "manual.txt", b"The device runs between 0 and 45 degrees.")

    assert client.delete("/api/documents/lease.txt").status_code == 204
    assert [document["filename"] for document in client.get("/api/documents").json()] == ["manual.txt"]


def test_deleting_a_document_removes_it_from_retrieval(client):
    upload(client)
    client.delete("/api/documents/lease.txt")
    body = client.post("/api/ask", json={"question": "notice period"}).json()

    assert body["answer"] == NOT_FOUND_ANSWER


def test_deleting_an_unknown_document_is_a_404(client):
    upload(client)

    assert client.delete("/api/documents/nothing-here.txt").status_code == 404


def test_delete_all_empties_the_library(client):
    upload(client)

    assert client.delete("/api/documents").status_code == 204
    assert client.get("/api/documents").json() == []
