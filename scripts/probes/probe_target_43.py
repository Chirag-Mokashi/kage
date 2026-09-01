import subprocess
import json
import sys

def run(cmd, input_data=None):
    return subprocess.run(cmd, capture_output=True, text=True, timeout=60, input=input_data)

def main():
    project = "empty-test-project-43"
    
    r = run(["kage", "init"])
    if r.returncode != 0:
        print(json.dumps({"verdict": "FAIL", "reason": "init failed", "stderr": r.stderr}))
        return 1
    
    r = run(["kage", "list", "--project", project])
    if r.returncode != 0:
        print(json.dumps({"verdict": "FAIL", "reason": "list command failed", "stderr": r.stderr}))
        return 1
    
    out = r.stdout.strip()
    if out == "" or "no notes" in out.lower() or "empty" in out.lower() or "0" in out:
        print(json.dumps({"verdict": "PASS", "output": out}))
        return 0
    else:
        print(json.dumps({"verdict": "FAIL", "reason": "unexpected output for empty project", "output": out}))
        return 1

if __name__ == "__main__":
    sys.exit(main())