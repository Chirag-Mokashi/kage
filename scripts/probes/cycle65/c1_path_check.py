"""
Cycle 65 Phase C1: is the cockpit's HTTP path equivalent to the in-process path?

Every number in Cycle 65 came from calling engine.run_agent() in-process. Real use
goes through `kage serve`'s POST /v1/agent. Both call the SAME function, so this
checks whether the surrounding differences (max_steps 6 vs 10, bash_timeout 30 vs
config's 120, HTTP framing) move the measured result.

Paired design: the same sampled tasks run BOTH ways in the same session, so
run-to-run drift is shared rather than confounded with the path difference.
Requires `kage serve` running with cwd = phase_c_sandbox (makes the agent system
prompt byte-identical to the harvest's, which chdir'd there too).

Grading imports phase_c_regrade.grade -- never reimplemented. Reimplementing it is
the exact bug that inverted this cycle's headline result once already.
"""
import argparse
import json
import os
import random
import sys
import time
import urllib.error
import urllib.request
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor, TimeoutError as FutTimeout
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parent.parent.parent
SANDBOX = HERE / "phase_c_sandbox"
sys.path.insert(0, str(REPO_ROOT / "src"))
sys.path.insert(0, str(HERE))

from kage import engine as _engine        # noqa: E402
from harness import _agent_cfg            # noqa: E402
from phase_c_regrade import grade         # noqa: E402

TOKEN = json.load(open(Path.home() / ".kage" / "config.json"))["serve_token"]
BASE = "http://localhost:11435"
CALL_TIMEOUT = 180  # the known Ollama hang (docs/backlog.md 2026-09-02) must not stall this


def http_agent(task: str) -> dict:
    req = urllib.request.Request(
        BASE + "/v1/agent", data=json.dumps({"task": task}).encode(),
        headers={"Authorization": f"Bearer {TOKEN}", "Content-Type": "application/json"},
        method="POST")
    with urllib.request.urlopen(req, timeout=CALL_TIMEOUT) as r:
        return json.loads(r.read())


def inproc_agent(task: str) -> dict:
    prev = os.getcwd()
    os.chdir(SANDBOX)
    try:
        return _engine.run_agent(task, _agent_cfg("qwen3:14b"), max_steps=6)
    finally:
        os.chdir(prev)


def run_arm(fn, task: dict) -> dict:
    """Bounded call: a hung thread leaks but never stalls the run."""
    t0 = time.time()
    with ThreadPoolExecutor(max_workers=1) as ex:
        try:
            res = ex.submit(fn, task["task"]).result(timeout=CALL_TIMEOUT)
        except FutTimeout:
            return {"error": "timeout", "correct": False, "n_steps": None, "elapsed": time.time() - t0}
        except Exception as e:
            return {"error": f"{type(e).__name__}: {e}", "correct": False, "n_steps": None,
                    "elapsed": time.time() - t0}
    ok = grade(res.get("answer"), task["expect"], task["expect_kind"], task["shape"])
    return {"error": None, "correct": ok, "n_steps": len(res.get("steps", [])),
            "answer": res.get("answer"), "elapsed": time.time() - t0}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--per-habit", type=int, default=4)
    ap.add_argument("--k", type=int, default=2)
    args = ap.parse_args()

    tasks = json.loads((HERE / "phase_c_tasks.json").read_text())
    by_habit = defaultdict(list)
    for t in tasks:
        by_habit[t["habit"]].append(t)
    rng = random.Random(651)
    sample = []
    for h in sorted(by_habit):
        sample += rng.sample(by_habit[h], min(args.per_habit, len(by_habit[h])))

    out = open(HERE / "c1_path_check.jsonl", "w")
    total = len(sample) * args.k * 2
    done = 0
    t0 = time.time()
    for task in sample:
        for trial in range(args.k):
            for arm, fn in (("inproc", inproc_agent), ("http", http_agent)):
                r = run_arm(fn, task)
                done += 1
                out.write(json.dumps({"task_id": task["id"], "habit": task["habit"],
                                      "shape": task["shape"], "arm": arm, "trial": trial,
                                      "expect": task["expect"], **r}) + "\n")
                out.flush()
                print(f"[{done}/{total}] {task['id']} {arm} "
                      f"{'PASS' if r['correct'] else 'FAIL'} "
                      f"steps={r['n_steps']} ({time.time()-t0:.0f}s)", flush=True)
    out.close()

    rows = [json.loads(l) for l in open(HERE / "c1_path_check.jsonl")]
    print("\n=== RESULT ===")
    for arm in ("inproc", "http"):
        a = [r for r in rows if r["arm"] == arm]
        c = sum(1 for r in a if r["correct"])
        st = [r["n_steps"] for r in a if r["n_steps"] is not None]
        errs = sum(1 for r in a if r["error"])
        print(f"{arm:7s}: {c}/{len(a)} = {100*c/len(a):.1f}%  "
              f"mean_steps={sum(st)/len(st):.2f}  errors={errs}")
    print("\nper-habit (inproc -> http):")
    for h in sorted({r["habit"] for r in rows}):
        i = [r for r in rows if r["habit"] == h and r["arm"] == "inproc"]
        p = [r for r in rows if r["habit"] == h and r["arm"] == "http"]
        print(f"  {h}: {100*sum(r['correct'] for r in i)/len(i):5.1f}% -> "
              f"{100*sum(r['correct'] for r in p)/len(p):5.1f}%")
    # per-task disagreement: the paired signal, not just the aggregate
    dis = 0
    for tid in {r["task_id"] for r in rows}:
        i = sum(r["correct"] for r in rows if r["task_id"] == tid and r["arm"] == "inproc")
        p = sum(r["correct"] for r in rows if r["task_id"] == tid and r["arm"] == "http")
        if i != p:
            dis += 1
            print(f"    disagree {tid}: inproc {i}/{args.k} vs http {p}/{args.k}")
    print(f"\ntasks where the two paths disagreed: {dis}/{len(sample)}")


if __name__ == "__main__":
    main()
