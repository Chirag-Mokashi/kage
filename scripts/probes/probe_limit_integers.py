#!/usr/bin/env python3
"""Probes kage ask --limit with 32-bit boundary integers (2147483647, -2147483648)."""
import json
import subprocess
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent.parent

def test_limit(limit_val):
    cmd = [
        "uv", "run", "kage", "ask",
        "--limit", str(limit_val),
        "--cloud", "--provider", "does-not-exist",
        "probe test -- ignore"
    ]
    try:
        # We pass input="y\n" to automatically confirm any "Proceed with partial context?" prompt.
        res = subprocess.run(
            cmd, cwd=REPO, capture_output=True, text=True, input="y\n", timeout=15
        )
        stdout = res.stdout.strip()
        stderr = res.stderr.strip()
        
        if "TypeError" in stderr:
            verdict = "TypeError (ChromaDB validation)"
        elif "OverflowError" in stderr:
            verdict = "OverflowError (SQLite boundary)"
        elif "Unknown provider" in stderr:
            verdict = "Success (passed DB checks, failed at dispatch as expected)"
        else:
            verdict = "Unexpected exit/crashed"

        return {
            "limit": str(limit_val),
            "exit_code": res.returncode,
            "verdict": verdict,
            "stderr_tail": stderr[-300:] if stderr else "",
            "stdout_tail": stdout[-300:] if stdout else ""
        }
    except Exception as e:
        return {
            "limit": str(limit_val),
            "error": str(e)
        }

def main():
    test_cases = [
        2147483647,      # 32-bit max int
        -2147483648      # 32-bit min int
    ]
    
    results = [test_limit(val) for val in test_cases]
    print(json.dumps(results, indent=2))

if __name__ == "__main__":
    main()
