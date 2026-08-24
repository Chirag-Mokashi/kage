import subprocess
import sys
import json
import shlex

def main():
    cmd = ["kage", "ask", "--cloud", "--provider", "does-not-exist", "what is 2+2"]
    timeout = 60
    try:
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        verdict = {
            "verdict": "fail",
            "reason": f"Command timed out after {timeout}s: {shlex.join(cmd)}"
        }
        print(json.dumps(verdict))
        sys.exit(1)
    except FileNotFoundError:
        verdict = {
            "verdict": "fail",
            "reason": f"kage command not found on PATH"
        }
        print(json.dumps(verdict))
        sys.exit(1)
    except Exception as e:
        verdict = {
            "verdict": "fail",
            "reason": f"Unexpected error running command: {e}"
        }
        print(json.dumps(verdict))
        sys.exit(1)

    output = result.stdout + result.stderr
    return_code = result.returncode

    # Check for failure (non-zero exit)
    if return_code == 0:
        verdict = {
            "verdict": "fail",
            "reason": f"Expected non-zero exit code for invalid provider, but got 0. Output: {output[:500]}"
        }
        print(json.dumps(verdict))
        sys.exit(1)

    # Check that error message mentions the provider name or "invalid"
    lower_output = output.lower()
    if "does-not-exist" not in lower_output and "provider" not in lower_output:
        verdict = {
            "verdict": "fail",
            "reason": f"Error output does not clearly mention provider or invalid name. Output: {output[:500]}"
        }
        print(json.dumps(verdict))
        sys.exit(1)

    # If we get here, it's a pass
    verdict = {
        "verdict": "pass",
        "reason": f"Non-zero exit code ({return_code}) and error message references the invalid provider. Output snippet: {output[:200]}"
    }
    print(json.dumps(verdict))
    sys.exit(0)

if __name__ == "__main__":
    main()