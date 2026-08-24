import subprocess, json, sys

def run(cmd, input=None):
    return subprocess.run(cmd, input=input, text=True, capture_output=True, timeout=60)

def main():
    q = "What is the capital of France?"
    a = run(["kage", "ask", q], input="y\n")
    s = run(["kage", "status"])

    verdict = {
        "status": "pass" if s.returncode == 0 else "fail",
        "reason": "kage status must succeed immediately after kage ask"
    }
    print(json.dumps(verdict))
    sys.exit(0 if verdict["status"] == "pass" else 1)

if __name__ == "__main__":
    main()