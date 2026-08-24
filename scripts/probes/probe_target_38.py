import subprocess, json, sys, os

def run_kage(args, input_text=None):
    cmd = ["kage"] + args
    kw = dict(capture_output=True, text=True, timeout=60)
    if input_text is not None:
        kw.update(input=input_text, text=True)
    return subprocess.run(cmd, **kw)

# Initialize a fresh kage instance in the sandbox home
subprocess.run(["kage", "init"], capture_output=True, timeout=60)

# Test 1: ask with valid identity
r1 = run_kage(["ask", "--identity", "personal", "--limit", "1", "--no-sources", "hello"])
ok1 = r1.returncode == 0 and "Sources" not in r1.stdout

# Test 2: ask with nonexistent identity (should prompt and accept with -y)
r2 = run_kage(["ask", "--identity", "nonexistent_xyz", "--limit", "1", "--no-sources", "hello"], input_text="y\n")
ok2 = r2.returncode == 0 and "Sources" not in r2.stdout

# Determine verdict
if ok1 and ok2:
    verdict = {"pass": True, "note": "Both identity scopes handled equivalently"}
else:
    verdict = {
        "pass": False,
        "note": f"Identity scope handling differs: valid={ok1}, nonexistent={ok2}"
    }

print(json.dumps(verdict))
sys.exit(0 if verdict["pass"] else 1)