import subprocess, sys, json

# Setup a fresh kage instance
subprocess.run(["kage", "init"], input="y\n", timeout=60)

# Save a simple note so ask has something to recall
subprocess.run(["kage", "remember", "--yes", "-y", "test note"], input="y\n", timeout=60)

# Test extreme integer limits for --limit
cases = [2147483647, -2147483648]
results = []

for limit in cases:
    proc = subprocess.run(
        ["kage", "ask", "--limit", str(limit), "test"],
        input="y\n",
        timeout=60,
        capture_output=True,
        text=True
    )
    results.append({
        "limit": limit,
        "returncode": proc.returncode,
        "stderr": proc.stderr.strip()
    })

# Determine verdict
all_ok = all(r["returncode"] == 0 for r in results)
if all_ok:
    verdict = {"status": "pass", "reason": "kage accepted extreme --limit values"}
else:
    verdict = {"status": "fail", "reason": "kage rejected extreme --limit values", "details": results}

print(json.dumps(verdict))
sys.exit(0 if verdict["status"] == "pass" else 1)