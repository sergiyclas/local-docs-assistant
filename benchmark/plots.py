"""Turn benchmark/results.json into the two charts used in the README.

    python -m benchmark.plots
"""

import argparse
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

from benchmark.runner import RESULTS_PATH  # noqa: E402

DOCS_DIR = Path(__file__).resolve().parent.parent / "docs"

BACKGROUND = "#0d1117"
SURFACE = "#151b23"
TEXT = "#e6ebf2"
MUTED = "#98a2b3"
ACCENT = "#34d399"
ACCENT_2 = "#60a5fa"


def style_axes(axes, title: str, ylabel: str) -> None:
    axes.set_facecolor(SURFACE)
    axes.set_title(title, color=TEXT, fontsize=12, pad=12)
    axes.set_ylabel(ylabel, color=MUTED, fontsize=10)
    axes.tick_params(colors=MUTED, labelsize=9)
    for spine in axes.spines.values():
        spine.set_color("#262e3a")
    axes.grid(axis="y", color="#262e3a", linewidth=0.8)
    axes.set_axisbelow(True)
    axes.margins(y=0.14)


def label_bars(axes, bars, fmt: str) -> None:
    for bar in bars:
        axes.text(
            bar.get_x() + bar.get_width() / 2,
            bar.get_height(),
            fmt.format(bar.get_height()),
            ha="center",
            va="bottom",
            color=TEXT,
            fontsize=9,
        )


def short(model: str) -> str:
    return model.split(":")[0] + "\n" + model.split(":", 1)[1].replace("-instruct-q4_K_M", " q4")


def speed_chart(results: list[dict], path: Path) -> None:
    figure, (left, right) = plt.subplots(1, 2, figsize=(11, 4.6), facecolor=BACKGROUND)
    names = [short(result["model"]) for result in results]

    bars = left.bar(names, [result["avg_ttft_ms"] / 1000 for result in results], color=ACCENT_2, width=0.55)
    style_axes(left, "Time to first token (lower is better)", "seconds")
    label_bars(left, bars, "{:.2f}")

    bars = right.bar(names, [result["avg_tokens_per_second"] for result in results], color=ACCENT, width=0.55)
    style_axes(right, "Generation speed (higher is better)", "tokens / second")
    label_bars(right, bars, "{:.0f}")

    figure.tight_layout()
    figure.savefig(path, dpi=140, facecolor=BACKGROUND)
    plt.close(figure)
    print(f"Written {path}")


def quality_chart(results: list[dict], path: Path) -> None:
    figure, (left, right) = plt.subplots(1, 2, figsize=(11, 4.6), facecolor=BACKGROUND)
    names = [short(result["model"]) for result in results]

    bars = left.bar(names, [result["score_percent"] for result in results], color=ACCENT, width=0.55)
    style_axes(left, "Answer accuracy against reference facts", "% of maximum score")
    left.set_ylim(0, 105)
    label_bars(left, bars, "{:.0f}%")

    bars = right.bar(names, [result["vram_mb"] / 1024 for result in results], color="#f59e0b", width=0.55)
    style_axes(right, "VRAM used by the loaded model", "GB")
    label_bars(right, bars, "{:.1f}")
    right.axhline(6.0, color="#ef767a", linewidth=1.2, linestyle="--")
    right.text(0.01, 6.05, "6 GB card", color="#ef767a", fontsize=9, transform=right.get_yaxis_transform())

    figure.tight_layout()
    figure.savefig(path, dpi=140, facecolor=BACKGROUND)
    plt.close(figure)
    print(f"Written {path}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Plot the benchmark results")
    parser.add_argument("--results", type=Path, default=RESULTS_PATH)
    parser.add_argument("--out-dir", type=Path, default=DOCS_DIR)
    arguments = parser.parse_args()

    if not arguments.results.exists():
        raise SystemExit(f"{arguments.results} not found. Run: python -m benchmark.runner")

    results = json.loads(arguments.results.read_text(encoding="utf-8"))["models"]
    arguments.out_dir.mkdir(parents=True, exist_ok=True)
    speed_chart(results, arguments.out_dir / "benchmark-speed.png")
    quality_chart(results, arguments.out_dir / "benchmark-quality.png")


if __name__ == "__main__":
    main()
