import logging

from app.privacy import install_network_monitor

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
install_network_monitor()

import uvicorn  # noqa: E402
from fastapi import FastAPI  # noqa: E402
from fastapi.responses import FileResponse  # noqa: E402
from fastapi.staticfiles import StaticFiles  # noqa: E402

from app.api.routes import VERSION, router  # noqa: E402
from app.api.schemas import HealthResponse  # noqa: E402
from app.llm import ollama  # noqa: E402
from app.rag import store  # noqa: E402
from config import HOST, PORT, STATIC_DIR  # noqa: E402

app = FastAPI(
    title="Local Docs Assistant",
    version=VERSION,
    description="Ask questions about your own documents with a local model. Nothing leaves your machine.",
)

app.include_router(router)
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


@app.get("/", include_in_schema=False)
async def index() -> FileResponse:
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/health", response_model=HealthResponse, tags=["system"])
async def health() -> HealthResponse:
    return HealthResponse(
        status="ok",
        version=VERSION,
        ollama="connected" if ollama.is_available() else "unreachable",
        documents=len(store.list_documents()),
    )


if __name__ == "__main__":
    uvicorn.run(app, host=HOST, port=PORT)
