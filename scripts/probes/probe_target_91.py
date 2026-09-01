import subprocess
import json
import sys

def run_kage(args, input_text=None, timeout=60):
    cmd = ["kage"] + args
    try:
        result = subprocess.run(
            cmd,
            input=input_text,
            capture_output=True,
            text=True,
            timeout=timeout
        )
        return result
    except subprocess.TimeoutExpired as e:
        return e

def main():
    # Use a query that matches an existing note in the user's memory
    query = "existing note content that should match"

    # Run kage recall with the query
    result = run_kage(["recall", query])

    # Prepare verdict
    verdict = {
        "command": ["kage", "recall", query],
        "returncode": result.returncode,
        "stdout": result.stdout,
        "stderr": result.stderr,
        "success": False
    }

    # Check if recall succeeded
    if result.returncode == 0 and result.stdout.strip():
        verdict["success"] = True
        verdict["message"] = "Recall returned results for existing note"
    else:
        verdict["message"] = "Recall failed to return results for existing note"

    # Print structured JSON verdict
    print(json.dumps(verdict, indent=2))

    # Exit with non-zero if failure
    if not verdict["success"]:
        sys.exit(1)

if __name__ == "__main__":
    main()