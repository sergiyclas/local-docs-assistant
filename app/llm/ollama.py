import json
import time
from dataclasses import dataclass

import httpx

from config import OLLAMA_URL

_TIMEOUT = httpx.Timeout(300.0, connect=5.0)


class OllamaError(RuntimeError):
    pass


@dataclass
class ChatResult:
    answer: str
    model: str
    ttft_ms: float
    total_ms: float
    output_tokens: int

    @property
    def tokens_per_second(self) -> float:
        generation_ms = self.total_ms - self.ttft_ms
        return self.output_tokens / (generation_ms / 1000) if generation_ms > 0 and self.output_tokens else 0.0


def list_models() -> list[str]:
    """Chat models installed in the local Ollama runtime, embedding models excluded."""
    try:
        response = httpx.get(f"{OLLAMA_URL}/api/tags", timeout=httpx.Timeout(10.0, connect=5.0))
        response.raise_for_status()
    except httpx.HTTPError as exc:
        raise OllamaError(f"Cannot reach Ollama at {OLLAMA_URL}: {exc}") from exc

    names = [model["name"] for model in response.json().get("models", [])]
    return sorted(name for name in names if "embed" not in name)


def is_available() -> bool:
    try:
        httpx.get(f"{OLLAMA_URL}/api/tags", timeout=httpx.Timeout(3.0, connect=2.0)).raise_for_status()
    except httpx.HTTPError:
        return False
    return True


def chat(model: str, system: str, user: str, temperature: float = 0.1) -> ChatResult:
    """Stream a chat completion so that time to first token is measured, not estimated."""
    payload = {
        "model": model,
        "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
        "stream": True,
        "options": {"temperature": temperature},
    }

    started = time.perf_counter()
    ttft: float | None = None
    parts: list[str] = []
    output_tokens = 0

    try:
        with httpx.stream("POST", f"{OLLAMA_URL}/api/chat", json=payload, timeout=_TIMEOUT) as response:
            response.raise_for_status()
            for line in response.iter_lines():
                if not line:
                    continue
                event = json.loads(line)
                if error := event.get("error"):
                    raise OllamaError(f"Ollama returned an error: {error}")
                content = event.get("message", {}).get("content", "")
                if content and ttft is None:
                    ttft = time.perf_counter() - started
                parts.append(content)
                if event.get("done"):
                    output_tokens = event.get("eval_count", 0)
    except httpx.HTTPError as exc:
        raise OllamaError(f"Ollama chat request failed: {exc}") from exc

    total = time.perf_counter() - started
    return ChatResult(
        answer="".join(parts).strip(),
        model=model,
        ttft_ms=(ttft if ttft is not None else total) * 1000,
        total_ms=total * 1000,
        output_tokens=output_tokens,
    )
