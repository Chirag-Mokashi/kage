import subprocess, sys, json, os

# Ensure kage is initialized in the sandbox
subprocess.run(["kage", "init"], input="y\n", timeout=60, check=True)

# Test 1: ask with valid identity
r1 = subprocess.run(
    ["kage", "ask", "--identity", "personal", "--limit", "0", "dummy"],
    input="y\n",
    timeout=60,
    capture_output=True,
    text=True,
)
ok1 = r1.returncode == 0

# Test 2: ask with nonexistent identity
r2 = subprocess.run(
    ["kage", "ask", "--identity", "nonexistent-identity-xyz", "--limit", "0", "dummy"],
    input="y\n",
    timeout=60,
    capture_output=True,
    text=True,
)
ok2 = r2.returncode == 0

# Determine verdict
if ok1 and ok2:
    verdict = "PASS"
else:
    verdict = "FAIL"

print(json.dumps({"verdict": verdict}))
sys.exit(0 if verdict == "PASS" else 1)