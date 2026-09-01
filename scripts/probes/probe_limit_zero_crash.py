#!/usr/bin/env python3
"""backlog.md: `kage ask --limit 0` -- unhandled ChromaDB TypeError, raw
traceback surfaces to the user instead of a clean error.

ponytail: throwaway diagnostic, zero LLM cost -- the dispatch itself runs
locally (Ollama), no cloud call is made before the crash.
"""
import json
import subprocess
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent.parent

if __name__ == "__main__":
    r = subprocess.run(
        ["uv", "run", "kage", "ask", "--limit", "0", "probe test -- ignore"],
        cwd=REPO, capture_output=True, text=True, timeout=60,
    )
    crashed = "Traceback" in r.stderr
    print(json.dumps(
        {"crashed": crashed, "returncode": r.returncode, "stderr_tail": r.stderr[-500:]},
        indent=2,
    ))
