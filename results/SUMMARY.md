# LLM Code Generation Benchmark — Results Summary

**Date:** 2026-04-22  
**Test Environment:** Coder workspace, Ubuntu 24.04, Python 3.12  
**Local GPU:** NVIDIA GPU via Ollama  

---

## 1. Overview

Six language models (2 cloud, 4 local) were given an identical prompt and asked to generate a complete Python application. The prompt:

> Build a Python command-line todo app with the following requirements:
> 1. SQLite database for persistence
> 2. Commands: add, list, complete, delete
> 3. Each todo has: id, title, created_at, completed (boolean)
> 4. Pretty-printed output with status indicators
> 5. Error handling for invalid inputs
> 6. Include a `if __name__ == '__main__'` block
>
> Respond with ONLY the Python code, no explanation.

**Scoring methodology:** Each model was evaluated on 10 feature checks (static analysis) and 7 functional tests (actually running the code with CLI arguments like `python todo.py add "Buy groceries"`). The quality score is a weighted combination: `(features_score / features_total) * 60 + (functional_passed / functional_total) * 40`, yielding a 0–100 scale.

---

## 2. Performance Comparison

| Model | Type | TTFT (s) | Total Time (s) | Output Tokens | Tok/s | Lines | Quality Score |
|-------|------|----------|-----------------|---------------|-------|-------|---------------|
| **Sonnet 4.6** | Cloud | 0.87 | 14.89 | 1,461 | 104.2 | 149 | **100** |
| **Opus 4.6** | Cloud | 1.23 | 19.06 | 1,324 | 74.3 | 157 | **100** |
| **Devstral** | Local | 2.24 | 10.26 | 723 | 90.2 | 99 | **100** |
| **Codestral 22B** | Local | 15.81 | 22.11 | 620 | 98.5 | 65 | 60 |
| **DeepSeek R1 14B** | Local | 11.74 | 20.64 | 1,707 | 191.7 | 156 | 60 |
| **Qwen 3.5B** | Local | 28.20 | 30.91 | 4,096 | 1,510.2 | 57 | **28** |

---

## 3. Key Findings

### Perfect Scores (100/100): Sonnet 4.6, Opus 4.6, Devstral

All three models produced fully functional CLI applications that passed every static feature check and every functional test. They correctly interpreted "command-line" as meaning **CLI-argument-based** invocation (`python todo.py add "Buy groceries"`), making them automatable and scriptable.

### Partial Scores (60/100): Codestral 22B, DeepSeek R1 14B

Both models passed all 10 feature checks (the code *contains* the right elements) but failed all 7 functional tests. The reason: they built **interactive menu-based applications** using `input()` loops instead of CLI-argument parsing. When the test harness invoked `python todo.py add "Buy groceries"`, these apps ignored the arguments, prompted for input on stdin, and crashed with `EOFError: EOF when reading a line`.

This is a valid interpretation of "command-line app" — interactive TUIs are real software — but it fails automated testing and is not what the prompt's wording ("Commands: add, list, complete, delete") most naturally implies.

### Lowest Score (28/100): Qwen 3.5B (MoE, 3.5B active params)

Qwen hit the **4,096 token generation limit** mid-code. The output was truncated in the middle of an f-string expression, producing a syntax error. As a result:
- Only 7/10 features detected (missing `complete`, `delete`, and `__main__` block — they were never generated)
- 0/7 functional tests passed (syntax error prevented execution)
- Quality score: 28

**However**, Qwen's raw throughput is extraordinary: **1,510 tok/s** — over 15x faster than Sonnet and 7x faster than DeepSeek R1. This is the MoE (Mixture of Experts) architecture at work: only 3.5B of the 35B parameters are active per token, enabling massive parallelism on GPU. With a higher token limit, this model might have produced a working result.

### Cloud vs. Local Speed

| Metric | Best Cloud | Best Local |
|--------|-----------|------------|
| Fastest TTFT | Sonnet 4.6 (0.87s) | Devstral (2.24s) |
| Fastest Total | Sonnet 4.6 (14.89s) | Devstral (10.26s) |
| Highest Tok/s | Sonnet 4.6 (104.2) | Qwen 3.5B (1,510.2) |

Devstral actually beat both cloud models on total generation time (10.26s vs 14.89s), while also achieving a perfect quality score. Local inference eliminates network latency and can be faster for moderate-length outputs on capable hardware.

### Devstral: The Standout Local Model

Devstral (Mistral's coding-focused model) is the clear winner among local models:
- **Perfect 100/100 quality score** — the only local model to achieve this
- **Fastest total generation time** of any model tested (10.26s), cloud or local
- **Lowest TTFT among local models** (2.24s) — 5x faster than Codestral, 12x faster than Qwen
- Concise output (723 tokens, 99 lines) — no wasted tokens, efficient code

---

## 4. Code Architecture Comparison

| Model | CLI Pattern | Structure | Notable Design Choices |
|-------|-------------|-----------|----------------------|
| **Sonnet 4.6** | `argparse` with subparsers | OOP (`TodoApp` class) | Emoji-rich output (✅📋🗑️), type hints, docstrings, `datetime.now().strftime()` for timestamps |
| **Opus 4.6** | `sys.argv` manual parsing | OOP (`TodoApp` class) | `sqlite3.Row` row factory, `datetime` objects stored directly (triggered Python 3.12 DeprecationWarning), usage help function |
| **Devstral** | `argparse` with subparsers | Procedural (functions + constants) | `CHECK (completed IN (0, 1))` constraint, `CURRENT_TIMESTAMP` default, minimal output — no emoji, clean and concise |
| **Codestral 22B** | Interactive `input()` loop | Procedural (functions) | Simplest implementation (65 lines), `while True` loop with `input()`, basic `✓`/`✗` status markers |
| **DeepSeek R1** | Interactive `input()` loop + menu | OOP (`Todo` dataclass + `TodoDb` class) | Most over-engineered: `Todo.from_dict()` classmethod, `clear_screen()` helper, separate command functions, menu display — 156 lines for an interactive app |
| **Qwen 3.5B** | `argparse` (truncated) | Procedural (truncated) | Was building a proper CLI app with argparse, table-formatted output (`f"{'ID':<5} {'Status':<8}"`), but ran out of tokens mid-f-string |

### Architecture Takeaway

The three models that scored 100 all used **CLI-argument parsing** (argparse or sys.argv), making their output directly testable via subprocess calls. The two models scoring 60 used **interactive input loops** — functionally correct programs, but incompatible with automated testing and standard Unix CLI conventions.

---

## 5. Speed Analysis

### Time to First Token (TTFT) — Matters for Interactive Use

TTFT determines how long a user waits before seeing any response in a chat interface or IDE copilot.

| Model | TTFT | Notes |
|-------|------|-------|
| Sonnet 4.6 | 0.87s | Near-instant, best UX |
| Opus 4.6 | 1.23s | Slightly slower, still excellent |
| Devstral | 2.24s | Fast for local — model was likely already loaded |
| DeepSeek R1 | 11.74s | Includes model loading time |
| Codestral 22B | 15.81s | Significant cold-start delay |
| Qwen 3.5B | 28.20s | Very slow TTFT despite fast generation — dominated by model loading / prefill of 35B params |

### Tokens per Second — Matters for Throughput / Batch Use

| Model | Tok/s | Notes |
|-------|-------|-------|
| Qwen 3.5B | 1,510.2 | MoE architecture — 3.5B active of 35B total. Absurd throughput. |
| DeepSeek R1 | 191.7 | Includes chain-of-thought reasoning tokens (1,707 total output) |
| Sonnet 4.6 | 104.2 | Solid cloud throughput |
| Codestral 22B | 98.5 | Good local throughput for a dense 22B model |
| Devstral | 90.2 | Slightly slower tok/s but produced far fewer tokens (efficient) |
| Opus 4.6 | 74.3 | Largest cloud model, slower but highest reasoning capability |

### The Qwen Paradox

Qwen 3.5B generates tokens **15x faster than any other model tested** but has the **worst TTFT** (28.2s) and the **worst quality** (28/100). The bottleneck is not generation speed — it's (a) model load / prefill time and (b) the 4,096 token limit cutting off output. This model would be interesting to revisit with a higher `num_predict` setting.

---

## 6. Recommendations

### For Production Coding Assistants
**Sonnet 4.6** — Best balance of speed, quality, and cost. Sub-second TTFT, 100% quality, and 104 tok/s make it ideal for interactive coding.

### For Complex / High-Stakes Code Generation
**Opus 4.6** — Slightly slower but offers the highest reasoning capability in the Anthropic lineup. Worth the extra seconds for architectural decisions and complex logic.

### For Local / Air-Gapped / Privacy-Sensitive Environments
**Devstral** — The only local model to score 100. Faster total time than both cloud models. If you need to keep code generation on-premises, this is the clear choice.

### For High-Throughput Batch Processing
**Qwen 3.5B** (with caveats) — At 1,510 tok/s, it could process massive batches of simple tasks. Requires raising the token limit and accepting lower quality on complex prompts. Better suited for code completion snippets than full application generation.

### Not Recommended for CLI Tool Generation
**Codestral 22B / DeepSeek R1** — Both defaulted to interactive `input()` patterns instead of CLI-argument parsing. They may perform well on other tasks, but for this specific benchmark they demonstrated a weaker understanding of "command-line app" conventions.

---

## Appendix: Raw Data

Full benchmark data available in [`benchmark_results.json`](./benchmark_results.json).  
Individual model outputs available as Python files in this directory:

- [`sonnet_4_6.py`](./sonnet_4_6.py) — 149 lines, argparse + OOP
- [`opus_4_6.py`](./opus_4_6.py) — 157 lines, sys.argv + OOP
- [`devstral.py`](./devstral.py) — 99 lines, argparse + procedural
- [`codestral_22b.py`](./codestral_22b.py) — 65 lines, interactive input loop
- [`deepseek_r1.py`](./deepseek_r1.py) — 156 lines, interactive menu + OOP
- [`qwen_3_5b.py`](./qwen_3_5b.py) — 57 lines, truncated (syntax error)
