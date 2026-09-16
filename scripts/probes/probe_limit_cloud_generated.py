#!/usr/bin/env python3
"""
Probe for kage ask --limit flag (cloud-generated shape).

Tests boundary and equivalence classes for the --limit parameter
controlling memory note retrieval count.
"""

import json
import subprocess
import sys
import time
from dataclasses import dataclass, asdict
from typing import List

@dataclass
class ProbeResult:
    limit_value: int
    exit_code: int
    stdout: str
    stderr: str
    has_traceback: bool
    timed_out: bool
    duration_ms: int

def run_probe(limit: int, timeout_sec: int = 15) -> ProbeResult:
    """Run kage ask with given --limit value and return structured result."""
    cmd = [
        "uv", "run", "kage", "ask",
        "--limit", str(limit),
        "--cloud", "--provider", "does-not-exist",
        "probe test -- ignore"
    ]
    
    start = time.perf_counter()
    timed_out = False
    try:
        # We pass input="y\n" to automatically confirm any "Proceed with partial context?" prompt.
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            input="y\n",
            timeout=timeout_sec
        )
        exit_code = result.returncode
        stdout = result.stdout
        stderr = result.stderr
    except subprocess.TimeoutExpired as e:
        timed_out = True
        exit_code = -1
        stdout = e.stdout or ""
        stderr = (e.stderr or "") + f"\n[timeout after {timeout_sec}s]"
    
    duration_ms = int((time.perf_counter() - start) * 1000)
    has_traceback = "Traceback" in stderr
    
    return ProbeResult(
        limit_value=limit,
        exit_code=exit_code,
        stdout=stdout,
        stderr=stderr,
        has_traceback=has_traceback,
        timed_out=timed_out,
        duration_ms=duration_ms
    )

def main() -> int:
    # Equivalence partitioning + boundary value analysis for --limit
    # Classes: negative / zero / one / typical / huge
    test_values: List[int] = [-1, 0, 1, 5, 1000]
    
    results = []
    for limit in test_values:
        print(f"Testing --limit {limit}...", file=sys.stderr)
        result = run_probe(limit)
        results.append(asdict(result))
        
        status = "TRACEBACK" if result.has_traceback else ("TIMEOUT" if result.timed_out else f"exit={result.exit_code}")
        print(f"  {status} ({result.duration_ms}ms)", file=sys.stderr)
    
    # Summary
    traceback_count = sum(1 for r in results if r["has_traceback"])
    timeout_count = sum(1 for r in results if r["timed_out"])
    nonzero_exit = sum(1 for r in results if r["exit_code"] not in (0, -1))
    
    report = {
        "probe": "kage_ask_limit",
        "test_values": test_values,
        "tracebacks": traceback_count,
        "timeouts": timeout_count,
        "nonzero_exits": nonzero_exit,
        "results": results
    }
    
    # Output JSON report
    print(json.dumps(report, indent=2))
    
    return 0

if __name__ == "__main__":
    sys.exit(main())
