"""
Cycle 65 Phase D4 -- targeted pass: the 55 held-out test tasks, base vs tuned.

Both arms run IDENTICALLY (same sandbox, same max_steps, same grader) so the only
variable is the model. Grading imports phase_c_regrade.grade -- never reimplemented.

Reported three ways, because one number would hide the two things that matter:
  * all 55            -- the headline
  * clean 43          -- excludes the 12 tasks that share BOTH file content and answer
                         with some training task (phase_c_test_contamination.json).
                         A gain that appears only in the full 55 is memorisation.
  * per habit / shape -- a tune can win overall and still break a habit or a format.
"""
import argparse
import json
import os
import sys
import time
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parent.parent.parent
SANDBOX = HERE / "phase_c_sandbox"
sys.path.insert(0, str(REPO_ROOT / "src"))
sys.path.insert(0, str(HERE))

from kage import engine as _engine        # noqa: E402
from harness import _agent_cfg            # noqa: E402
from phase_c_regrade import grade         # noqa: E402


def run_one(task: dict, model: str, max_steps: int) -> dict:
    prev = os.getcwd()
    os.chdir(SANDBOX)
    t0 = time.time()
    try:
        r = _engine.run_agent(task["task"], _agent_cfg(model), max_steps=max_steps)
        ok = grade(r.get("answer"), task["expect"], task["expect_kind"], task["shape"])
        return {"correct": ok, "answer": r.get("answer"), "n_steps": len(r.get("steps", [])),
                "error": None, "elapsed": round(time.time() - t0, 2)}
    except Exception as e:
        return {"correct": False, "answer": None, "n_steps": None,
                "error": f"{type(e).__name__}: {e}", "elapsed": round(time.time() - t0, 2)}
    finally:
        os.chdir(prev)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="qwen3:14b")
    ap.add_argument("--tuned", default="200=kage-d1-200:14b,500=kage-d1-500:14b")
    ap.add_argument("--k", type=int, default=5)
    ap.add_argument("--max-steps", type=int, default=6)
    ap.add_argument("--out", default="d4_eval.jsonl")
    args = ap.parse_args()

    tasks = {t["id"]: t for t in json.loads((HERE / "phase_c_tasks.json").read_text())}
    contam = json.loads((HERE / "phase_c_test_contamination.json").read_text())
    test_ids = contam["all_test_ids"]
    clean_ids = set(contam["clean_test_ids"])

    arms = [("base", args.base)] + [(f"tuned{cp}", m) for cp, m in
                                    (s.split("=", 1) for s in args.tuned.split(","))]
    out = open(HERE / args.out, "w")
    total = len(test_ids) * args.k * len(arms)
    done = 0
    t0 = time.time()
    # ARM-MAJOR ordering, deliberately: 3 x 9.3GB models exceed 24GB of RAM, so
    # alternating per task would make Ollama unload/reload the whole model every call.
    for arm, model in arms:
        for tid in test_ids:
            for trial in range(args.k):
                r = run_one(tasks[tid], model, args.max_steps)
                done += 1
                out.write(json.dumps({"task_id": tid, "habit": tasks[tid]["habit"],
                                      "shape": tasks[tid]["shape"], "arm": arm,
                                      "model": model, "trial": trial,
                                      "clean": tid in clean_ids, **r}) + "\n")
                out.flush()
                print(f"[{done}/{total}] {tid} {arm} {'PASS' if r['correct'] else 'FAIL'} "
                      f"({time.time()-t0:.0f}s)", flush=True)
    out.close()
    report(HERE / args.out, args.k)


def report(path, k):
    rows = [json.loads(l) for l in open(path)]

    def rates(sel):
        d = {}
        for arm in sorted({r["arm"] for r in rows}):
            a = [r for r in rows if r["arm"] == arm and sel(r)]
            if not a:
                continue
            bytask = defaultdict(list)
            for r in a:
                bytask[r["task_id"]].append(r["correct"])
            d[arm] = (100 * sum(r["correct"] for r in a) / len(a),           # trial-level
                      100 * sum(any(v) for v in bytask.values()) / len(bytask),  # pass@k
                      len(a))
        return d

    def line(label, sel):
        d = rates(sel)
        if "base" not in d:
            return
        b = d["base"]
        parts = [f"  {label:14s} base trial {b[0]:5.1f}% pass@{k} {b[1]:5.1f}% (n={b[2]})"]
        for arm in sorted(a for a in d if a != "base"):
            t = d[arm]
            parts.append(f"    | {arm}: trial {t[0]:5.1f}% ({t[0]-b[0]:+5.1f})  "
                         f"pass@{k} {t[1]:5.1f}% ({t[1]-b[1]:+5.1f})")
        print("\n".join(parts))

    print("\n=== D4 TARGETED PASS: base -> tuned ===")
    print("\nALL 55 test tasks:")
    line("overall", lambda r: True)
    print("\nCLEAN 43 (decontaminated -- the number to trust):")
    line("overall", lambda r: r["clean"])
    print("\nCONTAMINATED 12 (memorisable; expect inflation here):")
    line("overall", lambda r: not r["clean"])
    print("\nper habit (clean subset only):")
    for h in sorted({r["habit"] for r in rows}):
        line(h, lambda r, h=h: r["clean"] and r["habit"] == h)
    print("\nper shape (clean subset only):")
    for s in sorted({r["shape"] for r in rows}):
        line(s, lambda r, s=s: r["clean"] and r["shape"] == s)
    errs = [r for r in rows if r["error"]]
    print(f"\nerrors: {len(errs)}")


if __name__ == "__main__":
    main()
