import subprocess, json, sys

def main():
    proc = subprocess.run(["kage", "list", "--project", "kage-wall-test-a"], capture_output=True, text=True, timeout=60)
    data = {"exit_code": proc.returncode, "stdout": proc.stdout, "stderr": proc.stderr}
    if proc.returncode != 0:
        print(json.dumps(data))
        sys.exit(1)
    try:
        lines = proc.stdout.strip().splitlines()
        if len(lines) == 0:
            verdict = {"status": "fail", "reason": "no output"}
        else:
            verdict = {"status": "pass", "lines": lines}
    except Exception as e:
        verdict = {"status": "fail", "error": str(e)}
    print(json.dumps(verdict))
    sys.exit(0 if verdict["status"] == "pass" else 1)

if __name__ == "__main__":
    main()