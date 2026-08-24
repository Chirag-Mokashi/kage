import json
import subprocess
import sys

def run_kage(args, input_text=None, timeout=60):
    cmd = ["kage"] + args
    try:
        result = subprocess.run(
            cmd,
            input=input_text,
            text=True,
            capture_output=True,
            timeout=timeout
        )
        return result
    except subprocess.TimeoutExpired as e:
        print(json.dumps({"status": "error", "reason": "timeout", "command": cmd}))
        sys.exit(1)
    except Exception as e:
        print(json.dumps({"status": "error", "reason": str(e), "command": cmd}))
        sys.exit(1)

def main():
    result = run_kage(["scout", "status"])

    verdict = {
        "command": "kage scout status",
        "exit_code": result.returncode,
        "stdout": result.stdout.strip(),
        "stderr": result.stderr.strip(),
        "status": "success"
    }

    if result.returncode != 0:
        verdict["status"] = "failure"
        verdict["reason"] = "non-zero exit code"

    print(json.dumps(verdict, indent=2))
    sys.exit(0 if verdict["status"] == "success" else 1)

if __name__ == "__main__":
    main()