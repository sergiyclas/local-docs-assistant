"""Run the same questions and the same retrieved context through every local model.

Retrieval happens once per question, so the numbers compare generation only. Each model is
warmed up before it is measured and unloaded afterwards, which keeps the VRAM reading and
the time to first token honest.

    python -m benchmark.runner
"""

import argparse
import json
import platform
import time
from dataclasses import asdict, dataclass
from pathlib import Path

import httpx
import psutil

from app.ingest.pipeline import ingest
from app.llm import ollama
from app.rag.prompt import SYSTEM_PROMPT, build_user_prompt
from app.rag.retrieval import retrieve
from benchmark.scoring import MAX_SCORE, score_answer
from config import DEMO_DATA_DIR, OLLAMA_URL, SUPPORTED_EXTENSIONS

BENCHMARK_DIR = Path(__file__).resolve().parent
QUESTIONS_PATH = BENCHMARK_DIR / "questions.json"
REFERENCES_PATH = BENCHMARK_DIR / "reference_answers.json"
RESULTS_PATH = BENCHMARK_DIR / "results.json"

DEFAULT_MODELS = [
    "llama3.2:3b",
    "phi3.5:3.8b",
    "qwen2.5:7b-instruct-q4_K_M",
    "mistral:7b-instruct-q4_K_M",
]


@dataclass
class Answer:
    id: str
    question: str
    answer: str
    score: int
    ttft_ms: float
    total_ms: float
    tokens_per_second: float
    output_tokens: int


def index_demo_data() -> list[str]:
    indexed = []
    for path in sorted(DEMO_DATA_DIR.iterdir()):
        if path.suffix.lower() in SUPPORTED_EXTENSIONS:
            ingest(path.name, path.read_bytes())
            indexed.append(path.name)
    return indexed


def loaded_vram_mb(model: str) -> float:
    """Ollama reports how much of the loaded model currently sits in VRAM."""
    try:
        response = httpx.get(f"{OLLAMA_URL}/api/ps", timeout=10.0)
        response.raise_for_status()
    except httpx.HTTPError:
        return 0.0
    for entry in response.json().get("models", []):
        if entry.get("name") == model or entry.get("model") == model:
            return round(entry.get("size_vram", 0) / (1024**2), 1)
    return 0.0


def runtime_ram_mb() -> float:
    """Resident memory of the Ollama runtime processes, in megabytes."""
    total = 0
    for process in psutil.process_iter(["name", "memory_info"]):
        if (process.info["name"] or "").lower().startswith("ollama") and process.info["memory_info"]:
            total += process.info["memory_info"].rss
    return round(total / (1024**2), 1)


def unload(model: str) -> None:
    try:
        httpx.post(f"{OLLAMA_URL}/api/generate", json={"model": model, "keep_alive": 0}, timeout=30.0)
    except httpx.HTTPError:
        pass


def hardware() -> dict[str, str]:
    memory_gb = round(psutil.virtual_memory().total / (1024**3), 1)
    return {
        "os": f"{platform.system()} {platform.release()}",
        "cpu": platform.processor() or "unknown",
        "cores": str(psutil.cpu_count(logical=False) or "unknown"),
        "ram_gb": str(memory_gb),
    }


def run_model(model: str, prompts: list[tuple[dict, str]], references: dict) -> dict:
    print(f"\n=== {model} ===", flush=True)
    ollama.chat(model=model, system="You are a benchmark warm-up.", user="Reply with the word ready.")
    vram_mb = loaded_vram_mb(model)
    ram_mb = runtime_ram_mb()

    answers: list[Answer] = []
    for item, user_prompt in prompts:
        result = ollama.chat(model=model, system=SYSTEM_PROMPT, user=user_prompt)
        score = score_answer(result.answer, references[item["id"]]["facts"])
        answers.append(
            Answer(
                id=item["id"],
                question=item["question"],
                answer=result.answer,
                score=score,
                ttft_ms=round(result.ttft_ms, 1),
                total_ms=round(result.total_ms, 1),
                tokens_per_second=round(result.tokens_per_second, 2),
                output_tokens=result.output_tokens,
            )
        )
        print(f"  [{score}/{MAX_SCORE}] {item['id']:<22} {result.ttft_ms / 1000:>5.1f} s to first token", flush=True)

    unload(model)
    count = len(answers)
    return {
        "model": model,
        "vram_mb": vram_mb,
        "runtime_ram_mb": ram_mb,
        "avg_ttft_ms": round(sum(answer.ttft_ms for answer in answers) / count, 1),
        "avg_total_ms": round(sum(answer.total_ms for answer in answers) / count, 1),
        "avg_tokens_per_second": round(sum(answer.tokens_per_second for answer in answers) / count, 2),
        "avg_score": round(sum(answer.score for answer in answers) / count, 2),
        "score_percent": round(100 * sum(answer.score for answer in answers) / (count * MAX_SCORE), 1),
        "answers": [asdict(answer) for answer in answers],
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Benchmark local models on the demo documents")
    parser.add_argument("--models", nargs="+", default=DEFAULT_MODELS)
    parser.add_argument("--output", type=Path, default=RESULTS_PATH)
    arguments = parser.parse_args()

    if not ollama.is_available():
        raise SystemExit(f"Ollama is not reachable at {OLLAMA_URL}. Start it with: ollama serve")

    questions = json.loads(QUESTIONS_PATH.read_text(encoding="utf-8"))
    references = json.loads(REFERENCES_PATH.read_text(encoding="utf-8"))

    print("Indexing demo documents ...")
    documents = index_demo_data()
    print(f"  {len(documents)} documents: {', '.join(documents)}")

    print("Retrieving context once per question ...")
    prompts = []
    for item in questions:
        context = retrieve(item["question"])
        if not context:
            print(f"  WARNING: no context retrieved for {item['id']}")
        prompts.append((item, build_user_prompt(item["question"], context)))

    started = time.time()
    results = [run_model(model, prompts, references) for model in arguments.models]

    payload = {
        "hardware": hardware(),
        "documents": documents,
        "questions": len(questions),
        "max_score": MAX_SCORE,
        "duration_s": round(time.time() - started, 1),
        "models": results,
    }
    arguments.output.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print(f"\nWritten to {arguments.output}")

    print(f"\n{'model':<32}{'score':>8}{'ttft':>9}{'tok/s':>9}{'vram':>10}")
    for result in results:
        print(
            f"{result['model']:<32}{result['score_percent']:>7.1f}%{result['avg_ttft_ms'] / 1000:>8.1f}s"
            f"{result['avg_tokens_per_second']:>9.1f}{result['vram_mb']:>9.0f}M"
        )


if __name__ == "__main__":
    main()
