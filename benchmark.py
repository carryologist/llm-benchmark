#!/usr/bin/env python3
"""
LLM Benchmark — Todo App
=========================
Tests LLM models (Anthropic cloud + DeepSeek cloud + Ollama local) on the same
coding prompt, measuring TTFT, total generation time, token counts, and tokens/second.

Usage:
    pip install anthropic openai
    export ANTHROPIC_API_KEY="sk-..."
    export DEEPSEEK_API_KEY="sk-..."
    python3 benchmark.py
"""

import json
import os
import re
import time
from datetime import datetime, timezone
from pathlib import Path

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------

MODELS = [
    {
        "name": "Sonnet 4.6",
        "provider": "anthropic",
        "model_id": "claude-sonnet-4-20250514",
        "type": "cloud",
    },
    {
        "name": "Opus 4.6",
        "provider": "anthropic",
        "model_id": "claude-opus-4-20250514",
        "type": "cloud",
    },
    {
        "name": "DS V4-Flash",
        "provider": "deepseek",
        "model_id": "deepseek-v4-flash",
        "type": "cloud",
    },
    {
        "name": "DS V4-Pro",
        "provider": "deepseek",
        "model_id": "deepseek-v4-pro",
        "type": "cloud",
    },
    {
        "name": "Codestral 22B",
        "provider": "ollama",
        "model_id": "codestral:22b",
        "type": "local",
    },
    {
        "name": "DeepSeek R1",
        "provider": "ollama",
        "model_id": "deepseek-r1:14b",
        "type": "local",
    },
    {
        "name": "Devstral",
        "provider": "ollama",
        "model_id": "devstral:latest",
        "type": "local",
    },
    {
        "name": "Qwen 3.5B",
        "provider": "ollama",
        "model_id": "qwen3.5:35b-a3b",
        "type": "local",
    },
]

PROMPT = (
    "Build a Python command-line todo app with the following requirements:\n"
    "1. SQLite database for persistence\n"
    "2. Commands: add, list, complete, delete\n"
    "3. Each todo has: id, title, created_at, completed (boolean)\n"
    "4. Pretty-printed output with status indicators\n"
    "5. Error handling for invalid inputs\n"
    "6. Include a if __name__ == '__main__' block\n"
    "Respond with ONLY the Python code, no explanation."
)

OLLAMA_BASE_URL = "http://172.17.0.1:11434/v1"
DEEPSEEK_BASE_URL = "https://api.deepseek.com"
RESULTS_DIR = Path(__file__).parent / "results"
WARMUP_SECONDS = 5  # pause between models so Ollama can swap

# ---------------------------------------------------------------------------
# Table rendering helpers
# ---------------------------------------------------------------------------

# Column widths (content only, padding added separately)
COL_MODEL = 16
COL_TYPE = 5
COL_TTFT = 8
COL_TOTAL = 8
COL_TOKENS = 8
COL_TOKS = 10

HEADER_TITLE = "LLM Benchmark — Todo App"


def _pad(text: str, width: int) -> str:
    """Left-align *text* in a field of *width* characters."""
    return text[:width].ljust(width)


def print_table_top() -> None:
    """Print the table header (top border + title + column names)."""
    inner = COL_MODEL + COL_TYPE + COL_TTFT + COL_TOTAL + COL_TOKENS + COL_TOKS + 5 * 3 + 2 * 2
    # 5 separators (│) each take 3 chars with padding, 2 outer paddings
    total_inner = COL_MODEL + COL_TYPE + COL_TTFT + COL_TOTAL + COL_TOKENS + COL_TOKS + 5 * 3 + 2
    print("╔" + "═" * total_inner + "╗")
    print("║" + HEADER_TITLE.center(total_inner) + "║")
    print("╠" + "═" * total_inner + "╣")
    header = (
        "║ "
        + _pad("Model", COL_MODEL)
        + " │ "
        + _pad("Type", COL_TYPE)
        + " │ "
        + _pad("TTFT", COL_TTFT)
        + " │ "
        + _pad("Total", COL_TOTAL)
        + " │ "
        + _pad("Tokens", COL_TOKENS)
        + " │ "
        + _pad("Tok/s", COL_TOKS)
        + " ║"
    )
    print(header)
    sep = (
        "╠"
        + "─" * (COL_MODEL + 2)
        + "┼"
        + "─" * (COL_TYPE + 2)
        + "┼"
        + "─" * (COL_TTFT + 2)
        + "┼"
        + "─" * (COL_TOTAL + 2)
        + "┼"
        + "─" * (COL_TOKENS + 2)
        + "┼"
        + "─" * (COL_TOKS + 2)
        + "╣"
    )
    print(sep)


def print_table_row(name: str, mtype: str, ttft: str, total: str, tokens: str, toks: str) -> None:
    """Print a single data row."""
    row = (
        "║ "
        + _pad(name, COL_MODEL)
        + " │ "
        + _pad(mtype, COL_TYPE)
        + " │ "
        + _pad(ttft, COL_TTFT)
        + " │ "
        + _pad(total, COL_TOTAL)
        + " │ "
        + _pad(tokens, COL_TOKENS)
        + " │ "
        + _pad(toks, COL_TOKS)
        + " ║"
    )
    print(row)


def print_table_bottom() -> None:
    total_inner = COL_MODEL + COL_TYPE + COL_TTFT + COL_TOTAL + COL_TOKENS + COL_TOKS + 5 * 3 + 2
    print("╚" + "═" * total_inner + "╝")


# ---------------------------------------------------------------------------
# Code cleanup helpers
# ---------------------------------------------------------------------------

def strip_code_fences(text: str) -> str:
    """Remove markdown ```python ... ``` fences if present."""
    # Match opening fence with optional language tag and closing fence
    text = re.sub(r"^```(?:python|py)?\s*\n", "", text, count=1)
    text = re.sub(r"\n```\s*$", "", text, count=1)
    return text.strip()


def strip_think_tags(text: str) -> tuple[str, str]:
    """
    Remove <think>...</think> blocks (DeepSeek R1 reasoning).
    Returns (cleaned_text, thinking_text).
    """
    thinking_parts: list[str] = []

    def _collect(m: re.Match) -> str:
        thinking_parts.append(m.group(1))
        return ""

    cleaned = re.sub(r"<think>(.*?)</think>", _collect, text, flags=re.DOTALL)
    return cleaned.strip(), "\n".join(thinking_parts).strip()


def safe_name(model_name: str) -> str:
    """Convert a model name to a filesystem-safe string."""
    return re.sub(r"[^a-zA-Z0-9]+", "_", model_name).strip("_").lower()


# ---------------------------------------------------------------------------
# Benchmark runners per provider
# ---------------------------------------------------------------------------

def benchmark_anthropic(model: dict) -> dict:
    """
    Stream a completion from Anthropic and collect metrics.
    Uses client.messages.stream() for accurate TTFT measurement.
    """
    import anthropic

    api_key = os.environ.get("ANTHROPIC_API_KEY")
    if not api_key:
        raise RuntimeError("ANTHROPIC_API_KEY environment variable is not set")

    client = anthropic.Anthropic(api_key=api_key)

    full_text = ""
    ttft: float | None = None
    input_tokens = 0
    output_tokens = 0

    t_start = time.perf_counter()

    with client.messages.stream(
        model=model["model_id"],
        max_tokens=4096,
        messages=[{"role": "user", "content": PROMPT}],
    ) as stream:
        for event in stream:
            # Detect first content delta for TTFT
            if ttft is None and hasattr(event, "type"):
                if event.type == "content_block_delta":
                    ttft = time.perf_counter() - t_start
                    if hasattr(event.delta, "text"):
                        full_text += event.delta.text
                elif event.type == "content_block_start":
                    # Some SDK versions emit start first
                    pass
            elif hasattr(event, "type") and event.type == "content_block_delta":
                if hasattr(event.delta, "text"):
                    full_text += event.delta.text

        # Get the final message for usage stats
        final_message = stream.get_final_message()
        input_tokens = final_message.usage.input_tokens
        output_tokens = final_message.usage.output_tokens

    t_end = time.perf_counter()
    total_seconds = t_end - t_start

    if ttft is None:
        ttft = total_seconds  # fallback

    # Calculate tokens/second (output tokens / generation time after first token)
    generation_time = total_seconds - ttft if total_seconds > ttft else total_seconds
    tokens_per_second = output_tokens / generation_time if generation_time > 0 else 0.0

    return {
        "full_text": full_text,
        "ttft_seconds": round(ttft, 3),
        "total_seconds": round(total_seconds, 3),
        "input_tokens": input_tokens,
        "output_tokens": output_tokens,
        "tokens_per_second": round(tokens_per_second, 1),
    }


def benchmark_deepseek(model: dict) -> dict:
    """
    Stream a completion from DeepSeek via their OpenAI-compatible API.
    Strips <think>...</think> reasoning blocks from V4 models.
    """
    from openai import OpenAI

    api_key = os.environ.get("DEEPSEEK_API_KEY")
    if not api_key:
        raise RuntimeError("DEEPSEEK_API_KEY environment variable is not set")

    client = OpenAI(
        base_url=DEEPSEEK_BASE_URL,
        api_key=api_key,
    )

    full_text = ""
    ttft: float | None = None
    input_tokens = 0
    output_tokens = 0
    usage_found = False

    t_start = time.perf_counter()

    stream = client.chat.completions.create(
        model=model["model_id"],
        messages=[{"role": "user", "content": PROMPT}],
        max_tokens=4096,
        stream=True,
        stream_options={"include_usage": True},
    )

    for chunk in stream:
        if chunk.usage is not None:
            input_tokens = chunk.usage.prompt_tokens or 0
            output_tokens = chunk.usage.completion_tokens or 0
            usage_found = True

        if chunk.choices:
            delta = chunk.choices[0].delta
            if delta and delta.content:
                if ttft is None:
                    ttft = time.perf_counter() - t_start
                full_text += delta.content

    t_end = time.perf_counter()
    total_seconds = t_end - t_start

    if ttft is None:
        ttft = total_seconds

    if not usage_found:
        output_tokens = max(1, len(full_text) // 4)
        input_tokens = max(1, len(PROMPT) // 4)

    generation_time = total_seconds - ttft if total_seconds > ttft else total_seconds
    tokens_per_second = output_tokens / generation_time if generation_time > 0 else 0.0

    return {
        "full_text": full_text,
        "ttft_seconds": round(ttft, 3),
        "total_seconds": round(total_seconds, 3),
        "input_tokens": input_tokens,
        "output_tokens": output_tokens,
        "tokens_per_second": round(tokens_per_second, 1),
    }


def benchmark_ollama(model: dict) -> dict:
    """
    Stream a completion from Ollama via the OpenAI-compatible API.
    Uses stream_options to request usage info in the final chunk.
    """
    from openai import OpenAI

    client = OpenAI(
        base_url=OLLAMA_BASE_URL,
        api_key="ollama",
    )

    full_text = ""
    ttft: float | None = None
    input_tokens = 0
    output_tokens = 0
    usage_found = False

    t_start = time.perf_counter()

    stream = client.chat.completions.create(
        model=model["model_id"],
        messages=[{"role": "user", "content": PROMPT}],
        max_tokens=4096,
        stream=True,
        stream_options={"include_usage": True},
    )

    for chunk in stream:
        # Check for usage in the final chunk
        if chunk.usage is not None:
            input_tokens = chunk.usage.prompt_tokens or 0
            output_tokens = chunk.usage.completion_tokens or 0
            usage_found = True

        if chunk.choices:
            delta = chunk.choices[0].delta
            if delta and delta.content:
                if ttft is None:
                    ttft = time.perf_counter() - t_start
                full_text += delta.content

    t_end = time.perf_counter()
    total_seconds = t_end - t_start

    if ttft is None:
        ttft = total_seconds  # fallback

    # If usage was not provided, estimate output tokens (~4 chars per token)
    if not usage_found:
        output_tokens = max(1, len(full_text) // 4)
        # Rough estimate for input tokens
        input_tokens = max(1, len(PROMPT) // 4)

    # Calculate tokens/second
    generation_time = total_seconds - ttft if total_seconds > ttft else total_seconds
    tokens_per_second = output_tokens / generation_time if generation_time > 0 else 0.0

    return {
        "full_text": full_text,
        "ttft_seconds": round(ttft, 3),
        "total_seconds": round(total_seconds, 3),
        "input_tokens": input_tokens,
        "output_tokens": output_tokens,
        "tokens_per_second": round(tokens_per_second, 1),
    }


# ---------------------------------------------------------------------------
# Main orchestrator
# ---------------------------------------------------------------------------

def run_benchmark() -> None:
    """Run the full benchmark across all configured models."""
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)

    all_results: list[dict] = []
    print_table_top()

    for i, model in enumerate(MODELS):
        name = model["name"]
        provider = model["provider"]

        # Warmup pause between models (skip before the first)
        if i > 0:
            print(f"  ⏳ Waiting {WARMUP_SECONDS}s for model swap...")
            time.sleep(WARMUP_SECONDS)

        print(f"  ▶ Running {name} ({model['model_id']})...")

        try:
            if provider == "anthropic":
                raw = benchmark_anthropic(model)
            elif provider == "deepseek":
                raw = benchmark_deepseek(model)
            elif provider == "ollama":
                raw = benchmark_ollama(model)
            else:
                raise ValueError(f"Unknown provider: {provider}")

            full_text = raw["full_text"]

            # Strip thinking tags (DeepSeek R1 and V4 models)
            thinking_text = ""
            cleaned_text = full_text
            if "deepseek" in model["model_id"].lower() or provider == "deepseek":
                cleaned_text, thinking_text = strip_think_tags(full_text)

            # Strip markdown code fences
            code = strip_code_fences(cleaned_text)

            # Save generated code
            fname = safe_name(name) + ".py"
            (RESULTS_DIR / fname).write_text(code + "\n", encoding="utf-8")

            # Build result record
            result = {
                "name": name,
                "model_id": model["model_id"],
                "provider": provider,
                "type": model["type"],
                "ttft_seconds": raw["ttft_seconds"],
                "total_seconds": raw["total_seconds"],
                "input_tokens": raw["input_tokens"],
                "output_tokens": raw["output_tokens"],
                "tokens_per_second": raw["tokens_per_second"],
                "code_length_chars": len(code),
                "code_length_lines": len(code.splitlines()),
                "error": None,
            }

            if thinking_text:
                result["thinking_chars"] = len(thinking_text)

            all_results.append(result)

            # Print table row
            print_table_row(
                name=name,
                mtype=model["type"],
                ttft=f"{raw['ttft_seconds']:.2f}s",
                total=f"{raw['total_seconds']:.1f}s",
                tokens=str(raw["output_tokens"]),
                toks=str(raw["tokens_per_second"]),
            )

        except Exception as exc:
            # Log error and continue
            error_msg = f"{type(exc).__name__}: {exc}"
            all_results.append(
                {
                    "name": name,
                    "model_id": model["model_id"],
                    "provider": provider,
                    "type": model["type"],
                    "ttft_seconds": None,
                    "total_seconds": None,
                    "input_tokens": None,
                    "output_tokens": None,
                    "tokens_per_second": None,
                    "code_length_chars": None,
                    "code_length_lines": None,
                    "error": error_msg,
                }
            )
            print_table_row(
                name=name,
                mtype=model["type"],
                ttft="ERR",
                total="ERR",
                tokens="ERR",
                toks=error_msg[:10],
            )

    print_table_bottom()

    # -----------------------------------------------------------------------
    # Save JSON results
    # -----------------------------------------------------------------------
    output = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "prompt": PROMPT,
        "results": all_results,
    }

    results_path = RESULTS_DIR / "benchmark_results.json"
    results_path.write_text(json.dumps(output, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"\n✅ Results saved to {results_path}")


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    run_benchmark()
