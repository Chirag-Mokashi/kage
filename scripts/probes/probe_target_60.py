import json
import subprocess
import sys

def main():
    cmd = ["kage", "sensitive", "scan"]
    try:
        result = subprocess.run(
            cmd,
            input="y\n",
            timeout=60,
            capture_output=True,
            text=True
        )
    except Exception as e:
        print(json.dumps({"verdict": "fail", "reason": f"subprocess exception: {e}"}))
        sys.exit(1)

    if result.returncode == 0:
        print(json.dumps({"verdict": "pass"}))
    else:
        print(json.dumps({"verdict": "fail", "reason": "non-zero exit", "stderr": result.stderr}))
        sys.exit(1)

if __name__ == "__main__":
    main()