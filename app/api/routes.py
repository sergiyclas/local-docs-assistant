import json
import logging
import time
from collections.abc import Iterator

from fastapi import APIRouter, File, HTTPException, UploadFile
from fastapi.responses import StreamingResponse

from app import privacy
from app.api.schemas import (
    AskRequest,
    AskResponse,
    DocumentInfo,
    ModelsResponse,
    PrivacyResponse,
    Source,
    UploadResponse,
)
from app.ingest.parsers import UnsupportedFileError
from app.ingest.pipeline import ingest
from app.llm import ollama
from app.rag import store
from app.rag.embeddings import EmbeddingError
from app.rag.prompt import NOT_FOUND_ANSWER, SYSTEM_PROMPT, build_user_prompt
from app.rag.retrieval import retrieve
from app.rag.store import Retrieved
from config import DEFAULT_MODEL

VERSION = "1.0.0"
SNIPPET_LENGTH = 200

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api", tags=["assistant"])


@router.post("/documents", response_model=UploadResponse)
async def upload_document(file: UploadFile = File(...)) -> UploadResponse:
    data = await file.read()
    if not data:
        raise HTTPException(status_code=400, detail="The uploaded file is empty")
    try:
        result = ingest(file.filename or "document", data)
    except UnsupportedFileError as exc:
        raise HTTPException(status_code=415, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except EmbeddingError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    return UploadResponse(**result.__dict__)


@router.get("/documents", response_model=list[DocumentInfo])
async def list_documents() -> list[DocumentInfo]:
    return [DocumentInfo(**document.__dict__) for document in store.list_documents()]


@router.delete("/documents", status_code=204)
async def delete_documents() -> None:
    store.delete_all()


@router.delete("/documents/{filename}", status_code=204)
async def delete_document(filename: str) -> None:
    if not store.delete_document(filename):
        raise HTTPException(status_code=404, detail=f"No indexed document named {filename}")


@router.get("/models", response_model=ModelsResponse)
async def list_models() -> ModelsResponse:
    try:
        models = ollama.list_models()
    except ollama.OllamaError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    return ModelsResponse(models=models, default=DEFAULT_MODEL if DEFAULT_MODEL in models else (models[0] if models else ""))


def _to_source(item: Retrieved) -> Source:
    return Source(filename=item.filename, page=item.page, snippet=item.text[:SNIPPET_LENGTH].strip())


@router.post("/ask", response_model=AskResponse)
async def ask(request: AskRequest) -> AskResponse:
    model = request.model or DEFAULT_MODEL
    started = time.perf_counter()

    try:
        context = retrieve(request.question)
    except EmbeddingError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc

    if not context:
        return AskResponse(answer=NOT_FOUND_ANSWER, model=model, sources=[], elapsed_ms=(time.perf_counter() - started) * 1000)

    try:
        result = ollama.chat(model=model, system=SYSTEM_PROMPT, user=build_user_prompt(request.question, context))
    except ollama.OllamaError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc

    # A refusal means the retrieved chunks were not usable, so listing them as sources would lie.
    refused = NOT_FOUND_ANSWER.lower() in result.answer.lower()
    sources = [] if refused else [_to_source(item) for item in context]
    return AskResponse(answer=result.answer, model=model, sources=sources, elapsed_ms=(time.perf_counter() - started) * 1000)


def _event(name: str, payload: dict) -> str:
    return f"event: {name}\ndata: {json.dumps(payload)}\n\n"


def _answer_events(question: str, model: str) -> Iterator[str]:
    """Server-sent events: the answer token by token, then the sources it was built from.

    Sources come last on purpose – until the answer is complete we cannot tell whether the
    model used the retrieved chunks or refused, and announcing sources for a refusal lies.
    """
    started = time.perf_counter()
    try:
        context = retrieve(question)
    except EmbeddingError as exc:
        yield _event("error", {"detail": str(exc)})
        return

    if not context:
        yield _event("token", {"text": NOT_FOUND_ANSWER})
        yield _event("done", {"model": model, "sources": [], "elapsed_ms": (time.perf_counter() - started) * 1000})
        return

    parts: list[str] = []
    try:
        for chunk in ollama.stream_chat(model=model, system=SYSTEM_PROMPT, user=build_user_prompt(question, context)):
            if chunk.text:
                parts.append(chunk.text)
                yield _event("token", {"text": chunk.text})
    except ollama.OllamaError as exc:
        yield _event("error", {"detail": str(exc)})
        return

    refused = NOT_FOUND_ANSWER.lower() in "".join(parts).lower()
    sources = [] if refused else [_to_source(item).model_dump() for item in context]
    yield _event("done", {"model": model, "sources": sources, "elapsed_ms": (time.perf_counter() - started) * 1000})


@router.post("/ask/stream")
async def ask_stream(request: AskRequest) -> StreamingResponse:
    return StreamingResponse(
        _answer_events(request.question, request.model or DEFAULT_MODEL),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@router.get("/privacy", response_model=PrivacyResponse)
async def privacy_stats() -> PrivacyResponse:
    stats = privacy.get_stats()
    return PrivacyResponse(**stats.__dict__)
