#!/usr/bin/env python3
"""Run every probe_*.py / experiment_*.py script in one or more directories and
collect a combined JSON report -- no LLM involved on either side. For scripts
already written (via the cockpit chat-generate pipeline), running them is pure
mechanical subprocess execution; routing that through Agent mode's Ollama loop
adds nothing but exposure to its own bugs (see docs/backlog.md, 2026-08-13:
misreported final answers, unexecuted tool-call JSON leaking as an answer).

Usage:
    uv run python scripts/probes/run_batch.py
    uv run python scripts/probes/run_batch.py scripts/experiments
    uv run python scripts/probes/run_batch.py scripts/probes scripts/experiments --timeout 180

Judging/grading results against ground truth is deliberately NOT done here --
this just runs everything and saves raw output for later review (2026-08-13,
Chirag's call: defer grading until the weekly Claude quota resets).
"""
import argparse
import json
import pathlib
import subprocess
import sys
import time

REPO = pathlib.Path(__file__).resolve().parent.parent.parent
_SKIP_NAMES = {"run_batch.py", "run_test_pipeline.py"}


def _find_scripts(dirs: list[pathlib.Path]) -> list[pathlib.Path]:
    found = []
    for d in dirs:
        if not d.exists():
            continue
        for f in sorted(d.glob("*.py")):
            if f.name in _SKIP_NAMES or f.name.startswith("_"):
                continue
            if f.name.startswith("probe_") or f.name.startswith("experiment_"):
                found.append(f)
    return found


def run_one(script: pathlib.Path, timeout: int) -> dict:
    t0 = time.time()
    try:
        proc = subprocess.run(
            [sys.executable, str(script)],
            capture_output=True, text=True, timeout=timeout, check=False,
        )
        return {
            "script": str(script.relative_to(REPO)),
            "exit_code": proc.returncode,
            "elapsed_s": round(time.time() - t0, 1),
            "stdout": proc.stdout[-8000:],
            "stderr": proc.stderr[-2000:],
        }
    except subprocess.TimeoutExpired as e:
        out = e.stdout.decode(errors="replace") if isinstance(e.stdout, bytes) else (e.stdout or "")
        err = e.stderr.decode(errors="replace") if isinstance(e.stderr, bytes) else (e.stderr or "")
        return {
            "script": str(script.relative_to(REPO)),
            "exit_code": None,
            "elapsed_s": round(time.time() - t0, 1),
            "stdout": out[-8000:],
            "stderr": err[-2000:],
            "timed_out_after_s": timeout,
        }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("dirs", nargs="*", default=["scripts/probes", "scripts/experiments"],
                         help="Directories to scan for probe_*.py / experiment_*.py (default: both)")
    parser.add_argument("--timeout", type=int, default=300, help="Per-script timeout in seconds (default 300)")
    args = parser.parse_args()

    dirs = [REPO / d for d in args.dirs]
    scripts = _find_scripts(dirs)
    if not scripts:
        print(json.dumps({"error": "no probe_*.py / experiment_*.py scripts found", "dirs_scanned": args.dirs}, indent=2))
        return

    results = [run_one(s, args.timeout) for s in scripts]

    out_dir = REPO / "scripts" / "probes" / "_results"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"batch-{time.strftime('%Y%m%dT%H%M%S')}.json"
    out_path.write_text(json.dumps(results, indent=2))

    print(json.dumps({"ran": len(results), "saved_to": str(out_path.relative_to(REPO)), "results": results}, indent=2))


if __name__ == "__main__":
    main()
