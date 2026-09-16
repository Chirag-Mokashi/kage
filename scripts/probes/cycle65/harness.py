"""
Cycle 65 Phase A harness. Calls kage's REAL functions -- router._triage_simple
and engine.run_agent -- directly, never a reimplementation of their dispatch
shape (grounding rule, docs/cycle-65-local-model-finetuning-evaluation.md §4.2).

D3 hazard (backlog.md): _triage_simple reads cfg["model"], run_agent reads
cfg["ollama_model"] -- different keys. This harness NEVER reads either key from
kage's real config; the model under test is a harness parameter, passed
explicitly into a fresh cfg dict per call, naming the correct key for whichever
function is being called.

pass@5: every task is run 5 times per model. think:false always (matches the
real call sites). Raw HTTP via kage's own functions, never `ollama run` piped
through a terminal (the expanded-suite doc's documented false-FAIL cause).

Checkpointing: append-only JSONL, one line per (task, model, trial) -- survives
interruption, matches Cycle 60's harness precedent.

Run:
  python3 scripts/probes/cycle65/harness.py --model qwen3:14b --k 5
  python3 scripts/probes/cycle65/harness.py --model qwen3.5:9b-mlx --k 5
  python3 scripts/probes/cycle65/harness.py --model qwen3:14b --k 1 --limit 3   # smoke test
"""
import argparse
import json
import os
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parent.parent.parent
SANDBOX = HERE / "sandbox"
RESULTS = HERE / "results.jsonl"

sys.path.insert(0, str(REPO_ROOT / "src"))

from kage import router as _router          # noqa: E402
from kage import engine as _engine          # noqa: E402
from kage import http as _http              # noqa: E402
import grading                              # noqa: E402

with open(HERE / "tasks.json") as f:
    TASKS = json.load(f)

OLLAMA_URL = "http://localhost:11434"


# ---------------------------------------------------------------------------
# A1 raw-digit spy -- calls the REAL _triage_simple (so its return value is
# authoritative for grading) while also capturing the raw HTTP response text
# it received, via a thin wrapper around http._post_json, so we get the
# actual digit for diagnostic reporting from the SAME call rather than a
# second, potentially-different stochastic call.
# ---------------------------------------------------------------------------
def _triage_with_raw(question: str, model: str) -> tuple:
    captured = {}
    real_post = _http._post_json

    def spy(url, payload, headers=None, timeout=120):
        # bug fixed live during smoke test: an earlier version of this wrapper
        # called real_post(url, payload, timeout) positionally, which landed
        # the timeout INT into _post_json's headers= slot (real signature is
        # (url, payload, headers=None, timeout=120)) -- that threw inside
        # _post_json, and _triage_simple's own fail-closed `except Exception:
        # return False` swallowed it silently. Every A1 result came back
        # False/empty in 0.0s with no error surfaced anywhere. Caught only by
        # actually running it, not by reading the code -- exactly the mutation-
        # testing discipline this harness's own grading.py self-test enforces
        # on the graders, now proven to matter for the harness plumbing too.
        out = real_post(url, payload, headers=headers, timeout=timeout)
        captured["raw"] = out.get("response", "")
        return out

    _http._post_json = spy
    try:
        cfg = {"model": model, "auto_triage_max_simple": 2, "auto_triage_timeout": 30,
               "ollama_url": OLLAMA_URL}
        result = _router._triage_simple(question, cfg)
    finally:
        _http._post_json = real_post
    return result, captured.get("raw", "")


def run_a1(task: dict, model: str) -> dict:
    result, raw = _triage_with_raw(task["question"], model)
    return {"class_correct": grading.grade_a1(result, task["expected_class"]),
            "raw_response": raw, "triage_result": result}


def run_a5_triage(task: dict, model: str) -> dict:
    result, raw = _triage_with_raw(task["question"], model)
    return {"class_correct": grading.grade_a1(result, task["expected_class"]),
            "format_ok": grading.grade_a1_format(raw), "raw_response": raw}


def _agent_cfg(model: str) -> dict:
    return {"ollama_model": model, "ollama_url": OLLAMA_URL, "ollama_num_ctx": 16384,
            "agent_bash_timeout": 30, "serve_port": 11435}


def run_a2(task: dict, model: str) -> dict:
    prev_cwd = os.getcwd()
    os.chdir(SANDBOX)
    try:
        result = _engine.run_agent(task["task"], _agent_cfg(model), max_steps=6)
    finally:
        os.chdir(prev_cwd)
    grade = grading.grade_a2(result, task)
    return {**grade, "steps": result["steps"], "answer": result["answer"]}


def run_a3(task: dict, model: str) -> dict:
    prev_cwd = os.getcwd()
    os.chdir(SANDBOX)
    try:
        result = _engine.run_agent(task["task"], _agent_cfg(model), max_steps=8)
    finally:
        os.chdir(prev_cwd)
    grade = grading.grade_a3(result, task)
    return {**grade, "steps": result["steps"], "answer": result["answer"]}


_FILLER = (
    "The nightly maintenance window completed without incident. Routine checks "
    "passed across all monitored subsystems, and no operator action was required. "
)


def _padded_task(marker: str, question: str, position_pct: int) -> str:
    # ~4 chars/token heuristic against ollama_num_ctx=16384 -> ~65000 char budget.
    # Reserve room for the question + response; pad to position_pct of budget.
    budget_chars = 58000
    target_chars = int(budget_chars * position_pct / 100)
    before = (_FILLER * ((target_chars // len(_FILLER)) + 1))[:target_chars]
    after_chars = budget_chars - target_chars
    after = (_FILLER * ((after_chars // len(_FILLER)) + 1))[:after_chars]
    return f"{before}\n[NOTE: {marker}]\n{after}\n\n{question}"


def run_a4(task: dict, model: str) -> dict:
    padded = _padded_task(task["marker"], task["question"], task["position_pct"])
    result = _engine.run_agent(padded, _agent_cfg(model), max_steps=1)
    return {"content_correct": grading.grade_a4(result["answer"], task), "answer": result["answer"]}


def run_a5_agent(task: dict, model: str) -> dict:
    prev_cwd = os.getcwd()
    os.chdir(SANDBOX)
    try:
        result = _engine.run_agent(task["task"], _agent_cfg(model), max_steps=6)
    finally:
        os.chdir(prev_cwd)
    grade = grading.grade_a5_agent(result["answer"], task)
    return {**grade, "steps": result["steps"], "answer": result["answer"]}


RUNNERS = {"A1": run_a1, "A2": run_a2, "A3": run_a3, "A4": run_a4}


def run_one(task: dict, model: str) -> dict:
    if task["category"] == "A5":
        return run_a5_triage(task, model) if task["shape"] == "triage" else run_a5_agent(task, model)
    return RUNNERS[task["category"]](task, model)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True)
    ap.add_argument("--k", type=int, default=5)
    ap.add_argument("--limit", type=int, default=None, help="only run first N tasks (smoke test)")
    ap.add_argument("--category", default=None, help="only run this category (e.g. A1)")
    ap.add_argument("--prompt-variant", default=None,
                    help="apply c0_prompt_variant additions to engine._AGENT_SYSTEM "
                         "(\'all\' or a comma list: tool_use,bsd,verify). Test-only "
                         "override -- never an edit to src/kage/engine.py.")
    ap.add_argument("--out", default=None,
                    help="results file (default results.jsonl); C0 runs use their own "
                         "file so the Phase A baseline is never appended into")
    args = ap.parse_args()

    tasks = TASKS
    if args.category:
        tasks = [t for t in tasks if t["category"] == args.category]
    if args.limit:
        tasks = tasks[: args.limit]

    total = len(tasks) * args.k
    done = 0
    t0 = time.time()
    if args.prompt_variant:
        import c0_prompt_variant
        _engine._AGENT_SYSTEM = c0_prompt_variant.build(
            _engine._AGENT_SYSTEM, args.prompt_variant)
        print(f"PROMPT VARIANT ACTIVE: {args.prompt_variant} "
              f"(_AGENT_SYSTEM now {len(_engine._AGENT_SYSTEM)} chars)", flush=True)

    results_path = Path(args.out) if args.out else RESULTS
    if not results_path.is_absolute():
        results_path = HERE / results_path
    print(f"writing to {results_path}", flush=True)
    with open(results_path, "a") as out:
        for task in tasks:
            for trial in range(args.k):
                start = time.time()
                try:
                    grade = run_one(task, args.model)
                    error = None
                except Exception as e:  # noqa: BLE001 -- record and continue, never abort the sweep
                    grade, error = None, f"{type(e).__name__}: {e}"
                row = {
                    "task_id": task["id"], "category": task["category"], "model": args.model,
                    "trial": trial, "duration_s": round(time.time() - start, 3),
                    "grade": grade, "error": error,
                    "call_site": task.get("call_site"),
                }
                out.write(json.dumps(row) + "\n")
                out.flush()
                done += 1
                elapsed = time.time() - t0
                print(f"[{done}/{total}] {task['id']} trial={trial} model={args.model} "
                      f"{'OK' if error is None else 'ERROR: ' + error} "
                      f"({elapsed:.0f}s elapsed)", flush=True)


if __name__ == "__main__":
    main()
