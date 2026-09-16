"""
Cycle 65 E1 runner: patch engine.run_agent with the guarded mirror, then drive the REAL
Phase A harness so grading/pass-definitions are identical to every prior arm.
Usage: python3 e1_run.py --variant G1 --category A5 --k 5
"""
import argparse
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent.parent.parent / "src"))

import e1_guard                       # noqa: E402
from kage import engine as _engine    # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("--variant", required=True, choices=["G0", "G1", "G2"])
ap.add_argument("--model", default="qwen3:14b")
ap.add_argument("--category", default=None)
ap.add_argument("--k", type=int, default=5)
args = ap.parse_args()

V = args.variant
_orig = _engine.run_agent
_engine.run_agent = (lambda task, cfg, max_steps=10:
                     e1_guard.run_agent_guarded(task, cfg, max_steps, variant=V))
print(f"[e1] engine.run_agent patched -> guarded mirror, variant={V}", flush=True)

import harness  # noqa: E402
harness._engine.run_agent = _engine.run_agent   # harness holds its own module ref

out = f"e1_{V}_{args.category or 'all'}.jsonl"
sys.argv = ["harness.py", "--model", args.model, "--k", str(args.k), "--out", out]
if args.category:
    sys.argv += ["--category", args.category]
harness.main()
print(f"[e1] wrote {out}")
