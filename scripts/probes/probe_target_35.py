import json
import subprocess
import sys

def run_kage_ask_cloud_claude():
    cmd = [
        "kage",
        "ask",
        "--cloud",
        "--provider",
        "claude-sonnet",
        "what is 2+2"
    ]
    try:
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=60
        )
        return {
            "returncode": result.returncode,
            "stdout": result.stdout,
            "stderr": result.stderr
        }
    except subprocess.TimeoutExpired:
        return {
            "returncode": -1,
            "stdout": "",
            "stderr": "Command timed out after 60 seconds"
        }

def main():
    verdict = {
        "test": "kage_ask_cloud_claude_sonnet_2_plus_2",
        "description": "Test kage ask with --cloud --provider claude-sonnet for a simple arithmetic question",
        "quota_warning": "This test spends real Claude API quota. It is skipped by default.",
        "skipped": True,
        "observed": None
    }

    # Uncomment the following block ONLY if you confirm quota is acceptable
    # verdict["skipped"] = False
    # observed = run_kage_ask_cloud_claude()
    # verdict["observed"] = observed

    print(json.dumps(verdict, indent=2))
    if verdict.get("skipped", True):
        sys.exit(0)
    else:
        if verdict["observed"]["returncode"] != 0:
            sys.exit(1)
        else:
            sys.exit(0)

if __name__ == "__main__":
    main()