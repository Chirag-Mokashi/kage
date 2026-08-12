#!/usr/bin/env python3
"""backlog.md: `kage websearch status` reports reachable:yes even when
SearXNG returns 0 results on every query.

ponytail: throwaway diagnostic, zero LLM cost. Note: this only shows the
status command's own claim -- if it says reachable:no, that's a different
state (service down) than the original bug (service up, false-positive
reachable while silently returning nothing); doesn't confirm or refute the
original claim by itself.
"""
import json
import subprocess
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent.parent

if __name__ == "__main__":
    r = subprocess.run(
        ["uv", "run", "kage", "websearch", "status"], cwd=REPO, capture_output=True, text=True, timeout=30,
    )
    print(json.dumps({"stdout": r.stdout.strip(), "returncode": r.returncode}, indent=2))
