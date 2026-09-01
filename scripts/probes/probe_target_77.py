import subprocess, json, sys

def run_kage(args, input=None):
    return subprocess.run(["kage"] + args, input=input, capture_output=True, text=True, timeout=60)

def main():
    r = run_kage(["monitor", "status"])
    out = r.stdout.strip()
    if r.returncode != 0:
        verdict = {"status": "failed", "reason": "non_zero_exit", "stdout": out, "stderr": r.stderr}
        print(json.dumps(verdict))
        sys.exit(1)
    if "watching: yes" in out:
        state = "watching: yes"
    elif "no (paused)" in out:
        state = "no (paused)"
    elif "not installed" in out:
        state = "not installed"
    else:
        verdict = {"status": "failed", "reason": "unexpected_output", "output": out}
        print(json.dumps(verdict))
        sys.exit(1)
    verdict = {"status": "passed", "state": state}
    print(json.dumps(verdict))
    sys.exit(0)

if __name__ == "__main__":
    main()