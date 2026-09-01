import subprocess
import json
import sys

def run_kage_librarian_status():
    cmd = ["kage", "librarian", "status"]
    try:
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=60
        )
    except subprocess.TimeoutExpired:
        return {
            "status": "failure",
            "reason": "command timed out after 60s",
            "command": cmd,
            "stdout": "",
            "stderr": "timeout"
        }
    except Exception as e:
        return {
            "status": "failure",
            "reason": f"unexpected exception: {str(e)}",
            "command": cmd,
            "stdout": "",
            "stderr": str(e)
        }

    return {
        "status": "success" if result.returncode == 0 else "failure",
        "returncode": result.returncode,
        "command": cmd,
        "stdout": result.stdout,
        "stderr": result.stderr
    }

def main():
    verdict = run_kage_librarian_status()
    print(json.dumps(verdict, indent=2))
    sys.exit(0 if verdict["status"] == "success" else 1)

if __name__ == "__main__":
    main()
