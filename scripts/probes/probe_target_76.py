import subprocess, sys, json

def run_kage(args, input_text=None):
    cmd = ["kage"] + args
    kw = dict(capture_output=True, text=True, timeout=60)
    if input_text is not None:
        kw["input"] = input_text
        kw["text"] = True
    return subprocess.run(cmd, **kw)

try:
    res = run_kage(["librarian", "queue"])
    if res.returncode != 0:
        print(json.dumps({"code": 1, "reason": "kage librarian queue failed", "stderr": res.stderr}))
        sys.exit(1)
    out = res.stdout.strip()
    if not out:
        print(json.dumps({"code": 0, "reason": "queue is empty (valid)", "output": out}))
        sys.exit(0)
    print(json.dumps({"code": 0, "reason": "queue has content (valid)", "output": out}))
    sys.exit(0)
except subprocess.TimeoutExpired:
    print(json.dumps({"code": 1, "reason": "kage librarian queue timed out", "timeout": 60}))
    sys.exit(1)
except Exception as e:
    print(json.dumps({"code": 1, "reason": f"unexpected error: {e}"}))
    sys.exit(1)