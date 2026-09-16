"""
Cycle 65 Phase C pilot: harvest verified-correct trajectories for the 40 pilot_tasks.py
tasks, from both local models, k trials each. Calls the REAL engine.run_agent -- same
grounding rule as harness.py, never a reimplementation.

Deterministic grading only: strip/lowercase-compare the final answer against each task's
computed `expect` (pilot_tasks.py's ground truth, independently re-verified against the
real sandbox files before this ran -- see the cold-review-style check in that authoring
session). A trial's trajectory is kept as training data ONLY if the answer is correct --
§6.3 step 3: the signal is execution-verified output, not idealised text.

Usage:
  python3 pilot_harvest.py --model qwen3:14b --k 3
  python3 pilot_harvest.py --model qwen3.5:9b-mlx --k 3
"""
import argparse
import json
import os
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parent.parent.parent
SANDBOX = HERE / "pilot_sandbox"
OUT = HERE / "pilot_harvest.jsonl"

sys.path.insert(0, str(REPO_ROOT / "src"))
sys.path.insert(0, str(HERE))

from kage import engine as _engine  # noqa: E402
from harness import _agent_cfg      # noqa: E402
from pilot_tasks import ALL as TASKS  # noqa: E402


def norm(s: str) -> str:
    return s.strip().strip('"').strip("'").lower()


def run_one(task: dict, model: str) -> dict:
    prev_cwd = os.getcwd()
    os.chdir(SANDBOX)
    try:
        result = _engine.run_agent(task["task"], _agent_cfg(model), max_steps=6)
    finally:
        os.chdir(prev_cwd)
    correct = norm(result["answer"]) == norm(task["expect"])
    return {"steps": result["steps"], "answer": result["answer"], "correct": correct}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True)
    ap.add_argument("--k", type=int, default=3)
    args = ap.parse_args()

    total = len(TASKS) * args.k
    done = 0
    t0 = time.time()
    with open(OUT, "a") as out:
        for task in TASKS:
            for trial in range(args.k):
                start = time.time()
                try:
                    r = run_one(task, args.model)
                    error = None
                except Exception as e:  # noqa: BLE001 -- record and continue
                    r, error = None, f"{type(e).__name__}: {e}"
                row = {
                    "task_id": task["id"], "habit": task["habit"], "model": args.model,
                    "trial": trial, "task": task["task"], "expect": task["expect"],
                    "result": r, "error": error,
                    "duration_s": round(time.time() - start, 3),
                }
                out.write(json.dumps(row) + "\n")
                out.flush()
                done += 1
                ok = (r or {}).get("correct")
                print(f"[{done}/{total}] {task['id']} trial={trial} model={args.model} "
                      f"{'PASS' if ok else ('FAIL' if r else 'ERROR: ' + error)} "
                      f"({time.time()-t0:.0f}s elapsed)", flush=True)


if __name__ == "__main__":
    main()
