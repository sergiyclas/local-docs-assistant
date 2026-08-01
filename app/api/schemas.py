from pydantic import BaseModel, Field


class DocumentInfo(BaseModel):
    filename: str
    chunks: int
    pages: int


class UploadResponse(BaseModel):
    filename: str
    chunks: int
    pages: int
    already_indexed: bool


class Source(BaseModel):
    filename: str
    page: int | None = None
    snippet: str


class AskRequest(BaseModel):
    question: str = Field(min_length=1, max_length=1000)
    model: str | None = None


class AskResponse(BaseModel):
    answer: str
    model: str
    sources: list[Source]
    elapsed_ms: float


class ModelsResponse(BaseModel):
    models: list[str]
    default: str


class PrivacyResponse(BaseModel):
    external_requests: int
    local_requests: int
    external_hosts: list[str]


class HealthResponse(BaseModel):
    status: str
    version: str
    ollama: str
    documents: int
