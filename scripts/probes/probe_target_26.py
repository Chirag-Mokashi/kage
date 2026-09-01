#!/usr/bin/env python3
import json
import subprocess
import sys
import os

def run_kage_ask():
    cmd = ["kage", "ask", "--cloud", "--provider", "gemini", "what is 2+2"]
    try:
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=60
        )
        return result
    except subprocess.TimeoutExpired:
        return None
    except FileNotFoundError:
        return None

def main():
    verdict = {
        "test": "kage ask --cloud --provider gemini \"what is 2+2\"",
        "status": "unknown",
        "details": {},
        "stdout": "",
        "stderr": "",
        "returncode": None
    }

    if not os.path.exists(os.path.expanduser("~/.kage/config.yaml")):
        verdict["status"] = "skipped"
        verdict["details"]["reason"] = "kage not initialized (~/.kage/config.yaml missing)"
        print(json.dumps(verdict, indent=2))
        return 0

    result = run_kage_ask()

    if result is None:
        verdict["status"] = "error"
        verdict["details"]["reason"] = "kage command not found or timed out"
        print(json.dumps(verdict, indent=2))
        return 1

    verdict["stdout"] = result.stdout
    verdict["stderr"] = result.stderr
    verdict["returncode"] = result.returncode

    if result.returncode != 0:
        verdict["status"] = "failed"
        verdict["details"]["reason"] = f"kage exited with code {result.returncode}"
        if "api key" in result.stderr.lower() or "authentication" in result.stderr.lower():
            verdict["details"]["reason"] += " (likely missing API key for Gemini)"
        print(json.dumps(verdict, indent=2))
        return 1

    output_lower = result.stdout.lower()
    if "4" in output_lower or "four" in output_lower:
        verdict["status"] = "passed"
        verdict["details"]["reason"] = "Answer contains correct result (4/four)"
    else:
        verdict["status"] = "failed"
        verdict["details"]["reason"] = "Answer does not contain expected result '4' or 'four'"

    print(json.dumps(verdict, indent=2))
    return 0 if verdict["status"] == "passed" else 1

if __name__ == "__main__":
    sys.exit(main())