<div align="center">

# 🔒 Local Docs Assistant

### Ask questions about your own documents – with a model that runs on your machine

Upload a contract, a manual or an internal policy, and get answers backed by the exact file
and page they came from. Parsing, embeddings, retrieval and generation all happen locally
through Ollama, and the interface keeps a live counter of outbound network requests so the
privacy claim is something you can watch instead of something you have to believe.

[![CI](https://github.com/sergiyclas/local-docs-assistant/actions/workflows/ci.yml/badge.svg)](https://github.com/sergiyclas/local-docs-assistant/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)

</div>

---

## 🛠 Tech Stack

<div align="center">

**Backend**<br>
![Python](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-0.115-009688?logo=fastapi&logoColor=white)
![Uvicorn](https://img.shields.io/badge/Uvicorn-ASGI-499848?logo=gunicorn&logoColor=white)
![Pydantic](https://img.shields.io/badge/Pydantic-2.10-E92063?logo=pydantic&logoColor=white)

**Local AI / Retrieval**<br>
![Ollama](https://img.shields.io/badge/Ollama-local%20inference-000000?logo=ollama&logoColor=white)
![Chroma](https://img.shields.io/badge/Chroma-vector%20store-FF6F00?logo=chromatic&logoColor=white)
![Llama](https://img.shields.io/badge/Llama%203.2-3B-0866FF?logo=meta&logoColor=white)
![pypdf](https://img.shields.io/badge/pypdf-PDF%20parsing-CB3837)
![python-docx](https://img.shields.io/badge/python--docx-Word%20parsing-2B579A)

**Infrastructure**<br>
![Docker](https://img.shields.io/badge/Docker-2496ED?logo=docker&logoColor=white)
![GitHub Actions](https://img.shields.io/badge/GitHub%20Actions-2088FF?logo=githubactions&logoColor=white)
![Pytest](https://img.shields.io/badge/pytest-67%20tests-0A9EDC?logo=pytest&logoColor=white)
![Ruff](https://img.shields.io/badge/Ruff-linted-D7FF64?logo=ruff&logoColor=black)

</div>

---

## 🎬 Demo

<div align="center">

![Demo](docs/demo.gif)

*Indexing six documents locally, answers streamed token by token and cited down to the page,
switching the local model, a refusal for a question the documents do not cover, and removing a
document again – with the external request counter still at zero.*

**[▶ Watch the full video](docs/demo.mp4)**

</div>

<details>
<summary><b>Screenshots of every view</b></summary>

<br>

**Empty library** – nothing is indexed yet, and the suggestion chips show what to ask once
something is

![Empty library](docs/01-empty-library.png)

**First document indexed** – a PDF is parsed, chunked and embedded on the machine; the sidebar
reports how many chunks and pages it produced

![First document indexed](docs/02-first-document-indexed.png)

**The library** – six documents of four different formats, all searchable together

![Library](docs/03-library.png)

**An answer being streamed** – the text is captured mid-generation; tokens arrive one server-sent
event at a time instead of appearing all at once

![Streaming answer](docs/04-streaming-answer.png)

**Answer with page citations** – once the answer is complete, the chunks it was built from
follow, each labelled with its file and page number

![Answer with page sources](docs/05-answer-with-page-sources.png)

**A Word document answers the next question** – incident reporting times come out of the .docx
questionnaire, with its own paragraphs cited

![Answer from the Word file](docs/06-answer-from-the-word-file.png)

**Model picker** – every chat model installed in the local Ollama runtime, switchable per
question

![Model picker](docs/07-model-picker.png)

**Answer from the second model** – the same library, a different local model

![Second model answer](docs/08-second-model-answer.png)

**Honest refusal** – a question the documents do not answer returns a refusal and no sources,
instead of a fluent guess

![Refusal](docs/09-refusal.png)

**Removing one document** – the library is not all-or-nothing; a single file can be dropped
from the index

![Document removed](docs/10-document-removed.png)

**Privacy counter** – after uploads, embeddings and generation, the external request count is
still zero

![Privacy counter](docs/11-privacy-counter.png)

**API documentation** – the endpoints behind the interface

![API overview](docs/12-api-overview.png)

</details>

---

## 🚀 Quick Start

### Requirements

- Docker, or Python 3.12+ with [Ollama](https://ollama.com/download) installed
- Roughly 4 GB of disk for the two default models
- No API keys, no accounts, no internet connection after the models are pulled

### Run with Docker

```bash
git clone https://github.com/sergiyclas/local-docs-assistant.git
cd local-docs-assistant
docker compose up
```

Compose starts Ollama, pulls `nomic-embed-text` and `llama3.2:3b` into a named volume, and
then starts the app. The first run takes a few minutes while the models download.

### Run locally

```bash
git clone https://github.com/sergiyclas/local-docs-assistant.git
cd local-docs-assistant
pip install -r requirements.txt
ollama pull nomic-embed-text && ollama pull llama3.2:3b
python main.py
```

Then open **http://localhost:8300** for the interface, or **http://localhost:8300/docs** for
the API. Sample documents to try are in [`demo_data/`](demo_data).

---

## ✨ Features

### 🔒 Nothing leaves the machine

- Parsing, chunking, embeddings, retrieval and generation all run against a local Ollama
  runtime; there is no cloud provider in the code at all
- `app/privacy.py` patches the socket layer of the whole process, so every outbound
  connection – from this code or from any dependency – is classified and counted
- The footer shows the running total; anything that is not loopback or a private address
  turns the counter red and names the host it contacted
- Chroma's anonymised telemetry is switched off explicitly, because it would otherwise be
  the one thing in the stack that phones home

### 📄 Answers tied to a page

- Every chunk keeps its file name and, for PDFs, its page number through the whole pipeline
- Answers arrive with the exact chunks they were built from, so a claim can be checked
  against the source in seconds
- The model is instructed to cite the numbered context and to refuse when the context does
  not contain the answer

### 🙅 Refusals instead of guesses

- Retrieved chunks further than a cosine distance of 0.62 from the question are dropped
- If nothing survives, the question is refused without spending a single token on the model
- When the model itself refuses, the sources are suppressed as well – listing chunks that
  were not used would misrepresent where the answer came from

### ⌨️ Answers as they are generated

- `/api/ask/stream` sends the answer as server-sent events, so the text appears token by
  token instead of after a wait
- The sources arrive in the final event, not the first: until the answer is finished there is
  no way to tell whether the model used the retrieved chunks or refused them
- `/api/ask` still returns the whole answer in one response for scripted use

### 🔄 Any local model, per question

- The model dropdown is filled from the Ollama runtime, so anything installed shows up
- The choice applies to the next question; the index does not change, which is what makes
  the comparison meaningful
- Re-uploading the same file is detected by content hash and does not duplicate chunks

### 📊 A benchmark, not a claim

- `benchmark/runner.py` runs the same 14 questions and the same retrieved context through
  four local models
- Scoring is deterministic: each reference answer lists the facts that must appear, and
  matching is done in code – no LLM judge, no API cost, repeatable on someone else's laptop
- Retrieval happens once per question, so the numbers compare generation only

---

## 📈 Benchmark

Four models under 6 GB of VRAM, 14 questions over the five demo documents, identical
retrieved context for every model. Each model is warmed up before measurement and unloaded
afterwards.

| Model | Parameters | Accuracy | Time to first token | Generation | VRAM |
|:---|:---|---:|---:|---:|---:|
| `llama3.2:3b` | 3B | **100 %** | 3.2 s | 68 tok/s | 2.6 GB |
| `phi3.5:3.8b` | 3.8B | 93 % | 3.1 s | 60 tok/s | 3.7 GB |
| `qwen2.5:7b-instruct-q4_K_M` | 7B | **100 %** | 3.4 s | 21 tok/s | 4.3 GB |
| `mistral:7b-instruct-q4_K_M` | 7B | 79 % | 3.5 s | 22 tok/s | 4.3 GB |

> Measured on an RTX 4050 Laptop GPU (6 GB), Ryzen 8-core CPU, 24 GB RAM, Windows 11.
> The whole run takes about ten minutes. Your numbers will differ; the point is that you can
> produce your own instead of trusting these.

Two things stand out. A 3B model matched a 7B model on accuracy while generating three times
faster and leaving half the card free – on a 6 GB laptop GPU, bigger is not automatically
better. And every single point lost by Mistral and Phi was a refusal on a question the
retrieved context did answer, not an invented fact. For a tool that reads your contracts,
that is the failure mode you want: the models under-answer instead of making things up.

Time to first token is dominated by processing the retrieved context, which is why it stays
close to three seconds across all four models while generation speed differs by a factor of
three.

<div align="center">

![Speed](docs/benchmark-speed.png)

![Quality and memory](docs/benchmark-quality.png)

</div>

Reproduce with:

```bash
python -m benchmark.runner    # writes benchmark/results.json
python -m benchmark.plots     # writes the two charts into docs/
```

---

## 🏗 Architecture

```mermaid
flowchart LR
    U([User]) -->|"1 - upload PDF/MD/TXT"| API[FastAPI]
    API --> ING[Ingest: parse + chunk]
    ING -->|chunks| EMB[Ollama embeddings<br/>nomic-embed-text]
    EMB --> VS[(Chroma<br/>persistent, local)]
    U -->|"2 - ask"| API
    API -->|query embedding| EMB
    EMB --> VS
    VS -->|top-k chunks| P[Prompt builder]
    P --> LLM[Ollama chat<br/>selected model]
    LLM -->|answer| API
    API -->|"answer + sources (file, page)"| U
```

**How a request flows**

1. An uploaded file is parsed – PDFs page by page with `pypdf`, Word documents with
   `python-docx` (paragraphs and table cells), Markdown and text as one block – and split into chunks of at most 900 characters with a 150-character overlap, on
   paragraph and sentence borders.
2. Chunks are embedded in batches by `nomic-embed-text` and stored in a persistent Chroma
   collection together with their file name and page number. The chunk ids derive from the
   file's content hash, so re-uploading the same document overwrites rather than duplicates.
3. A question is embedded the same way and matched against the collection with cosine
   distance. Matches beyond the cut-off are discarded.
4. The surviving chunks are numbered into the prompt, the selected local model answers, and
   the answer is returned with the chunks as sources.

**Project layout**

```
app/
├── ingest/      PDF, Word, Markdown and text parsing, chunking, the ingest pipeline
├── rag/         embedding client, Chroma store, retrieval, prompt building
├── llm/         Ollama chat client with token timing, installed model list
├── api/         FastAPI routes and schemas
└── privacy.py   process-wide outbound connection monitor
static/          interface (vanilla HTML/CSS/JS, no build step)
benchmark/       questions, reference answers, runner, deterministic scoring, charts
demo_data/       six sample documents in four formats
tests/           67 tests, no GPU and no network required
```

---

## 📡 API

| Method | Endpoint | Description |
|:---|:---|:---|
| `POST` | `/api/documents` | Upload and index a PDF, Word, Markdown or text file (`file` form field) |
| `GET` | `/api/documents` | List the indexed documents with their chunk and page counts |
| `DELETE` | `/api/documents` | Delete every indexed document |
| `DELETE` | `/api/documents/{filename}` | Delete one document by name |
| `POST` | `/api/ask` | Ask a question. Body: `question`, optional `model`. Returns the answer and its sources |
| `POST` | `/api/ask/stream` | The same question as server-sent events: `token` per chunk, then `done` with the sources |
| `GET` | `/api/models` | Chat models installed in the local Ollama runtime |
| `GET` | `/api/privacy` | Outbound connection counters for the process |
| `GET` | `/health` | Health probe with the Ollama connection status |

**Example**

```bash
curl -X POST http://localhost:8300/api/ask \
  -H "Content-Type: application/json" \
  -d '{"question": "How much notice must be given to terminate the lease?"}'
```

```json
{
  "answer": "Either party may terminate with sixty (60) days' written notice. [1]",
  "model": "llama3.2:3b",
  "sources": [
    {
      "filename": "residential-lease-agreement.pdf",
      "page": 2,
      "snippet": "Either party may terminate this Agreement at the end of the initial term ..."
    }
  ],
  "elapsed_ms": 4812.6
}
```

---

## ⚙️ Configuration

| Variable | Description | Default |
|:---|:---|:---|
| `HOST` / `PORT` | Server bind address | `0.0.0.0` / `8300` |
| `OLLAMA_URL` | Address of the Ollama runtime | `http://localhost:11434` |
| `DEFAULT_MODEL` | Model used when the request names none | `llama3.2:3b` |
| `EMBEDDING_MODEL` | Model used for embeddings | `nomic-embed-text` |
| `CHROMA_DIR` | Directory of the persistent vector store | `./data/chroma` |
| `CHUNK_SIZE` / `CHUNK_OVERLAP` | Chunking in characters | `900` / `150` |
| `TOP_K` | Chunks retrieved per question | `5` |
| `MAX_DISTANCE` | Cosine distance above which a chunk is treated as irrelevant | `0.62` |
| `MAX_UPLOAD_BYTES` | Upload size limit | `20971520` |

---

## 🧪 Testing

```bash
pip install pytest ruff
pytest          # 67 tests
ruff check .
```

The suite runs offline: Ollama is replaced by a deterministic bag-of-words embedding and a
stub chat model, while Chroma runs for real against a temporary directory. It covers
chunking boundaries and overlap, PDF page numbering, the address classification behind the
privacy counter, retrieval cut-offs, the upload and refusal paths of the API, and the
benchmark scoring – including a check that every reference answer scores full marks against
its own facts.

---

## 🗺 Roadmap

- HTML ingestion
- Hybrid search with a keyword pass and a reranking step

---

## 📬 Contact

**Serhiy Dzen** – AI Software Engineer

[![Email](https://img.shields.io/badge/Email-sergiyclas@gmail.com-EA4335?logo=gmail&logoColor=white)](mailto:sergiyclas@gmail.com)
[![LinkedIn](https://img.shields.io/badge/LinkedIn-in/sergiyclas-0A66C2?logo=linkedin&logoColor=white)](https://www.linkedin.com/in/sergiyclas/)
[![GitHub](https://img.shields.io/badge/GitHub-sergiyclas-181717?logo=github&logoColor=white)](https://github.com/sergiyclas)

---

<div align="center">

Licensed under the [MIT License](LICENSE)

</div>
