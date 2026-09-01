import json
import subprocess
import sys

def main():
    cmd = ["kage", "privacy", "review"]
    try:
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=60,
            check=True
        )
    except subprocess.CalledProcessError as e:
        result = e

    output = result.stdout.strip()
    if not output:
        verdict = {
            "test": "kage privacy review empty queue",
            "status": "failed",
            "reason": "no output produced on empty queue"
        }
        print(json.dumps(verdict))
        sys.exit(1)

    verdict = {
        "test": "kage privacy review empty queue",
        "status": "passed",
        "output": output
    }
    print(json.dumps(verdict))
    sys.exit(0)

if __name__ == "__main__":
    main()
