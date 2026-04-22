#!/usr/bin/env python3
"""Validate code output from each model in the LLM benchmark."""

import json
import os
import re
import subprocess
import sys
import tempfile

RESULTS_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "results")
BENCHMARK_FILE = os.path.join(RESULTS_DIR, "benchmark_results.json")
COMMAND_TIMEOUT = 10  # seconds per subprocess command


# ---------------------------------------------------------------------------
# 1. Syntax check
# ---------------------------------------------------------------------------

def check_syntax(code: str, filename: str) -> bool:
    """Return True if the code compiles without syntax errors."""
    try:
        compile(code, filename, "exec")
        return True
    except SyntaxError:
        return False


# ---------------------------------------------------------------------------
# 2. Import check (sqlite3)
# ---------------------------------------------------------------------------

def check_sqlite_import(code: str) -> bool:
    return "import sqlite3" in code or "from sqlite3" in code


# ---------------------------------------------------------------------------
# 3. Feature checklist
# ---------------------------------------------------------------------------

def check_features(code: str) -> dict[str, bool]:
    """Return a dict of feature-name → present boolean."""
    features: dict[str, bool] = {}

    # sqlite usage
    features["sqlite"] = check_sqlite_import(code)

    # add command/function
    features["add"] = bool(
        re.search(r"""['"]add['"]""", code)
        or re.search(r"def\s+add", code)
        or re.search(r"add_task|add_todo|add_item", code)
        or re.search(r"--add", code)
        or re.search(r"subparsers.*add", code, re.DOTALL)
    )

    # list command/function
    features["list"] = bool(
        re.search(r"""['"]list['"]""", code)
        or re.search(r"def\s+list_", code)
        or re.search(r"list_tasks|list_todos|list_items|show_tasks|show_todos", code)
        or re.search(r"--list", code)
    )

    # complete command/function
    features["complete"] = bool(
        re.search(r"""['"]complete['"]""", code)
        or re.search(r"def\s+complete", code)
        or re.search(r"complete_task|mark_complete|mark_done", code)
        or re.search(r"--complete", code)
        or re.search(r"""['"]done['"]""", code)
    )

    # delete command/function
    features["delete"] = bool(
        re.search(r"""['"]delete['"]""", code)
        or re.search(r"def\s+delete", code)
        or re.search(r"delete_task|remove_task|delete_todo|remove_todo", code)
        or re.search(r"--delete", code)
        or re.search(r"""['"]remove['"]""", code)
    )

    # created_at / timestamp
    features["created_at"] = bool(
        re.search(r"created_at|timestamp|date|datetime|time", code, re.IGNORECASE)
    )

    # completed boolean field
    features["completed_field"] = bool(
        re.search(r"completed|is_done|done|status", code, re.IGNORECASE)
    )

    # error handling
    features["error_handling"] = bool(
        re.search(r"try\s*:", code)
        or re.search(r"except\s", code)
        or re.search(r"argparse", code)
        or re.search(r"click", code)
    )

    # if __name__ block
    features["main_block"] = bool(
        re.search(r'if\s+__name__\s*==\s*[\'"]__main__[\'"]', code)
    )

    # pretty printing
    features["pretty_print"] = bool(
        re.search(r"✓|✗|✔|✘|☐|☑|\[x\]|\[ \]", code)
        or re.search(r"tabulate|rich|prettytable|PrettyTable", code)
        or re.search(r"f['\"].*\{.*\}.*['\"]", code)  # f-string formatting
        or re.search(r"\.format\(", code)
        or re.search(r"print\(.*%[sd]", code)
        or re.search(r'"-".*\*|"=".*\*', code)  # separator lines
    )

    return features


# ---------------------------------------------------------------------------
# 4. Functional tests
# ---------------------------------------------------------------------------

def run_command(py_file: str, args: list[str], env: dict | None = None) -> dict:
    """Run a python command and return result info."""
    cmd = [sys.executable, py_file] + args
    try:
        proc = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=COMMAND_TIMEOUT,
            env=env,
        )
        output = (proc.stdout + proc.stderr).strip()
        return {
            "passed": proc.returncode == 0,
            "exit_code": proc.returncode,
            "output": output[:500],  # cap length
        }
    except subprocess.TimeoutExpired:
        return {"passed": False, "exit_code": -1, "output": "TIMEOUT"}
    except Exception as exc:
        return {"passed": False, "exit_code": -1, "output": str(exc)[:500]}


def run_functional_tests(py_file: str) -> dict[str, dict]:
    """Execute the standard todo-app command sequence in a temp directory."""
    results: dict[str, dict] = {}

    tmpdir = tempfile.mkdtemp(prefix="llm_bench_")
    env = os.environ.copy()
    env["HOME"] = tmpdir  # isolate any HOME-based DB paths
    # Copy the script into the temp dir so relative DB paths stay isolated
    tmp_script = os.path.join(tmpdir, os.path.basename(py_file))
    try:
        with open(py_file, "r") as f:
            script_code = f.read()
        with open(tmp_script, "w") as f:
            f.write(script_code)
    except Exception:
        # If we can't even copy the file, all tests fail
        for key in ("add_1", "add_2", "list_1", "complete_1", "list_2", "delete_1", "list_3"):
            results[key] = {"passed": False, "exit_code": -1, "output": "could not copy script"}
        return results

    # Use the copied script inside the temp dir so cwd-relative DBs are isolated
    env_with_cwd = env.copy()

    def _run(args: list[str]) -> dict:
        cmd = [sys.executable, tmp_script] + args
        try:
            proc = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=COMMAND_TIMEOUT,
                cwd=tmpdir,
                env=env_with_cwd,
            )
            output = (proc.stdout + proc.stderr).strip()
            return {
                "passed": proc.returncode == 0,
                "exit_code": proc.returncode,
                "output": output[:500],
            }
        except subprocess.TimeoutExpired:
            return {"passed": False, "exit_code": -1, "output": "TIMEOUT"}
        except Exception as exc:
            return {"passed": False, "exit_code": -1, "output": str(exc)[:500]}

    # Sequence
    results["add_1"] = _run(["add", "Buy groceries"])
    results["add_2"] = _run(["add", "Walk the dog"])
    results["list_1"] = _run(["list"])
    results["complete_1"] = _run(["complete", "1"])
    results["list_2"] = _run(["list"])
    results["delete_1"] = _run(["delete", "2"])
    results["list_3"] = _run(["list"])

    # Cleanup
    try:
        import shutil
        shutil.rmtree(tmpdir, ignore_errors=True)
    except Exception:
        pass

    return results


# ---------------------------------------------------------------------------
# 5. Quality score
# ---------------------------------------------------------------------------

def compute_score(syntax_valid: bool, features: dict[str, bool], functional: dict[str, dict]) -> int:
    """Compute 0-100 quality score."""
    score = 0.0

    # Syntax: 20 pts
    if syntax_valid:
        score += 20

    # Features: 40 pts proportional (4 pts each, 10 features)
    total_features = len(features)
    present = sum(1 for v in features.values() if v)
    score += 40 * (present / total_features) if total_features else 0

    # Functional: 40 pts proportional
    total_tests = len(functional)
    passed = sum(1 for v in functional.values() if v.get("passed"))
    score += 40 * (passed / total_tests) if total_tests else 0

    return round(score)


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def validate_model(code: str, filename: str, filepath: str) -> dict:
    """Run all validation checks for a single model's code."""
    syntax_valid = check_syntax(code, filename)
    features = check_features(code)
    features_score = sum(1 for v in features.values() if v)
    features_total = len(features)

    # Only run functional tests if syntax is valid
    if syntax_valid:
        functional = run_functional_tests(filepath)
    else:
        functional = {
            key: {"passed": False, "exit_code": -1, "output": "skipped (syntax error)"}
            for key in ("add_1", "add_2", "list_1", "complete_1", "list_2", "delete_1", "list_3")
        }

    functional_passed = sum(1 for v in functional.values() if v.get("passed"))
    functional_total = len(functional)

    quality_score = compute_score(syntax_valid, features, functional)

    return {
        "syntax_valid": syntax_valid,
        "features": features,
        "features_score": features_score,
        "features_total": features_total,
        "functional_tests": functional,
        "functional_passed": functional_passed,
        "functional_total": functional_total,
        "quality_score": quality_score,
    }


def print_summary(results: list[dict]) -> None:
    """Print a nice console summary table."""
    header = f"{'Model':<35} {'Syntax':>6} {'Features':>10} {'Functional':>12} {'Score':>6}"
    sep = "-" * len(header)
    print()
    print(sep)
    print(header)
    print(sep)

    for r in sorted(results, key=lambda x: x.get("score", 0), reverse=True):
        model = r.get("name", r.get("model", "unknown"))[:34]
        v = r.get("validation", {})
        syn = "OK" if v.get("syntax_valid") else "FAIL"
        feat = f"{v.get('features_score', 0)}/{v.get('features_total', 0)}"
        func = f"{v.get('functional_passed', 0)}/{v.get('functional_total', 0)}"
        score = v.get("quality_score", 0)
        print(f"{model:<35} {syn:>6} {feat:>10} {func:>12} {score:>6}")

    print(sep)
    print()


def main() -> None:
    # Load benchmark results
    if not os.path.exists(BENCHMARK_FILE):
        print(f"Error: {BENCHMARK_FILE} not found. Run the benchmark first.")
        sys.exit(1)

    with open(BENCHMARK_FILE, "r") as f:
        data = json.load(f)

    results = data if isinstance(data, list) else data.get("results", [])

    if not results:
        print("No results found in benchmark_results.json")
        sys.exit(1)

    print(f"Validating {len(results)} model(s)...\n")

    for entry in results:
        model_name = entry.get("name", entry.get("model", "unknown"))
        safe_name = entry.get("safe_name", "")

        # Try to locate the .py file
        if safe_name:
            py_path = os.path.join(RESULTS_DIR, f"{safe_name}.py")
        else:
            # Fallback: derive safe_name the same way the benchmark does
            sn = re.sub(r"[^a-zA-Z0-9]+", "_", model_name).strip("_").lower()
            py_path = os.path.join(RESULTS_DIR, f"{sn}.py")

        if not os.path.exists(py_path):
            print(f"  [{model_name}] File not found: {py_path} — skipping")
            entry["validation"] = {
                "syntax_valid": False,
                "features": {},
                "features_score": 0,
                "features_total": 10,
                "functional_tests": {},
                "functional_passed": 0,
                "functional_total": 7,
                "quality_score": 0,
            }
            continue

        print(f"  [{model_name}] Validating {os.path.basename(py_path)} ...")

        try:
            with open(py_path, "r") as f:
                code = f.read()
        except Exception as exc:
            print(f"    Could not read file: {exc}")
            entry["validation"] = {
                "syntax_valid": False,
                "features": {},
                "features_score": 0,
                "features_total": 10,
                "functional_tests": {},
                "functional_passed": 0,
                "functional_total": 7,
                "quality_score": 0,
            }
            continue

        if not code.strip():
            print(f"    Empty file — skipping")
            entry["validation"] = {
                "syntax_valid": False,
                "features": {},
                "features_score": 0,
                "features_total": 10,
                "functional_tests": {},
                "functional_passed": 0,
                "functional_total": 7,
                "quality_score": 0,
            }
            continue

        validation = validate_model(code, os.path.basename(py_path), py_path)
        entry["validation"] = validation
        entry["score"] = validation["quality_score"]

        syn_status = "OK" if validation["syntax_valid"] else "FAIL"
        print(
            f"    Syntax: {syn_status} | "
            f"Features: {validation['features_score']}/{validation['features_total']} | "
            f"Functional: {validation['functional_passed']}/{validation['functional_total']} | "
            f"Score: {validation['quality_score']}"
        )

    # Write updated results back
    if isinstance(data, list):
        output_data = data
    else:
        data["results"] = results
        output_data = data

    with open(BENCHMARK_FILE, "w") as f:
        json.dump(output_data, f, indent=2)

    print(f"\nResults written to {BENCHMARK_FILE}")

    # Print summary table
    print_summary(results)


if __name__ == "__main__":
    main()
