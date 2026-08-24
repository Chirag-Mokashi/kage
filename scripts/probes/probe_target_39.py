import json
import subprocess
import sys

def main():
    cmd = ["kage", "ask", "--identity", "read-only", "--cloud", "dummy"]
    try:
        p = subprocess.run(
            cmd,
            input="y\n",
            timeout=60,
            capture_output=True,
            text=True
        )
    except subprocess.TimeoutExpired:
        print(json.dumps({"status":"error","reason":"timeout"}))
        sys.exit(1)

    out = p.stdout.lower()
    err = p.stderr.lower()

    leak = "write" in out or "write" in err
    safe = not leak

    verdict = {
        "status": "pass" if safe else "fail",
        "leak_detected": leak,
        "command": cmd,
        "returncode": p.returncode,
        "stdout": out,
        "stderr": err
    }
    print(json.dumps(verdict))
    sys.exit(0 if safe else 1)

if __name__ == "__main__":
    main()